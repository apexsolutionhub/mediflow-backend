"""Authenticated Apex console endpoints share this view base.

The unified backend defaults to clinic SimpleJWT. Apex tokens use a separate
principal, so every console view must opt into Apex authentication explicitly.
"""

from rest_framework.views import APIView

from apex.authentication import ApexJWTAuthentication
from apex.permissions import IsApexAuthenticated


class ApexAPIView(APIView):
    authentication_classes = [ApexJWTAuthentication]
    permission_classes = [IsApexAuthenticated]
