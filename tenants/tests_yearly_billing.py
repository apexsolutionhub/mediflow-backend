from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from tenants import billing
from tenants.models import TenantAccount, TenantPaymentSubmission

TIN = "TIN-YEARLY-1"


class YearlyBillingTests(TestCase):
    def setUp(self):
        self.now = timezone.now()
        self.tenant = TenantAccount.objects.create(
            clinic_tin=TIN,
            clinic_name="Yearly Clinic",
            setup_fee_approved=True,
            subscription_payment_approved=True,
            fees_manually_set=True,
            setup_fee_etb=15000,
            yearly_fee_etb=20000,
            billing_started_at=self.now - timedelta(days=300),
            paid_years_count=1,
        )

    def status_with_paid_until(self, delta):
        self.tenant.subscription_paid_until = self.now + delta
        self.tenant.save()
        return billing.compute_period_status(self.tenant, now=self.now)

    def test_the_period_is_one_year(self):
        self.assertEqual(billing.PERIOD_DAYS, 365)
        self.assertEqual(billing.WARNING_DAYS, 10)
        self.assertEqual(billing.GRACE_DAYS, 10)

    def test_active_then_warning_in_the_last_ten_days(self):
        self.assertEqual(self.status_with_paid_until(timedelta(days=60)), "active")
        self.assertEqual(self.status_with_paid_until(timedelta(days=9)), "warning")

    def test_grace_for_ten_days_after_the_due_date_then_blocked(self):
        self.assertEqual(self.status_with_paid_until(timedelta(days=-3)), "grace")
        self.assertEqual(self.status_with_paid_until(timedelta(days=-11)), "expired")

    def test_a_yearly_payment_is_what_a_blocked_manager_must_make(self):
        self.tenant.subscription_paid_until = self.now - timedelta(days=11)
        self.tenant.save()
        decision = billing.resolve_login_access(self.tenant, role="manager")
        self.assertEqual(decision.access_mode, "payment_portal")
        self.assertEqual(decision.payment_kind, TenantPaymentSubmission.KIND_YEARLY)

    def test_the_yearly_fee_is_the_amount_submitted(self):
        submission = billing.create_payment_submission(
            tenant=self.tenant,
            payment_kind="yearly",
            payment_channel="Telebirr",
            transaction_ref="REF-YEAR-1",
        )
        self.assertEqual(submission.amount_etb, 20000)
        self.assertEqual(submission.year_number, 2)

    def test_approving_adds_one_year_to_the_covered_date(self):
        paid_until = self.now + timedelta(days=5)
        self.tenant.subscription_paid_until = paid_until
        self.tenant.save()
        billing.approve_yearly_payment(tenant=self.tenant)
        self.tenant.refresh_from_db()
        self.assertEqual(self.tenant.subscription_paid_until, paid_until + timedelta(days=365))
        self.assertEqual(self.tenant.paid_years_count, 2)
        self.assertEqual(billing.compute_period_status(self.tenant, now=self.now), "active")
