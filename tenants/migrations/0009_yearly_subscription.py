"""Subscription is paid once a year instead of every quarter.

- yearly_fee_etb becomes the one subscription fee (old quarterly fee x 4); quarterly_fee_etb is dropped.
- paid_quarters_count -> paid_years_count, quarter_number -> year_number.
- Payment submissions of kind "quarterly" become "yearly".
Each tenant keeps the subscription_paid_until date it already has.
"""

from django.db import migrations, models
from django.db.models import F


def quarterly_to_yearly(apps, schema_editor):
    Tenant = apps.get_model("tenants", "TenantAccount")
    Submission = apps.get_model("tenants", "TenantPaymentSubmission")
    Tenant.objects.update(yearly_fee_etb=F("quarterly_fee_etb") * 4)
    for tenant in Tenant.objects.filter(paid_quarters_count__gt=0).only("id", "paid_quarters_count"):
        years = max(1, -(-tenant.paid_quarters_count // 4))
        Tenant.objects.filter(pk=tenant.pk).update(paid_quarters_count=years)
    Submission.objects.filter(payment_kind="quarterly").update(payment_kind="yearly")


def yearly_to_quarterly(apps, schema_editor):
    Tenant = apps.get_model("tenants", "TenantAccount")
    Submission = apps.get_model("tenants", "TenantPaymentSubmission")
    Tenant.objects.update(quarterly_fee_etb=F("yearly_fee_etb") / 4)
    Submission.objects.filter(payment_kind="yearly").update(payment_kind="quarterly")


class Migration(migrations.Migration):

    dependencies = [
        ("tenants", "0008_tenantaccount_provisioned_by_apex"),
    ]

    operations = [
        migrations.RunPython(quarterly_to_yearly, yearly_to_quarterly),
        migrations.RemoveField(model_name="tenantaccount", name="quarterly_fee_etb"),
        migrations.AlterField(
            model_name="tenantaccount",
            name="yearly_fee_etb",
            field=models.PositiveIntegerField(default=20000),
        ),
        migrations.RenameField(model_name="tenantaccount", old_name="paid_quarters_count", new_name="paid_years_count"),
        migrations.RenameField(model_name="tenantpaymentsubmission", old_name="quarter_number", new_name="year_number"),
        migrations.AlterField(
            model_name="tenantpaymentsubmission",
            name="payment_kind",
            field=models.CharField(choices=[("setup", "Setup"), ("yearly", "Yearly")], db_index=True, max_length=20),
        ),
        # The pricing catalog table belongs to mediflow_admin; only this app's picture of it changes.
        migrations.RemoveField(model_name="subscriptionpricingrule", name="quarterly_fee_etb"),
        migrations.AlterField(
            model_name="subscriptionpricingrule",
            name="yearly_fee_etb",
            field=models.PositiveIntegerField(default=20000),
        ),
    ]
