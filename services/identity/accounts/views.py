import logging

from django.contrib.auth import get_user_model
from django.http import JsonResponse
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .permissions import IsOrganizationAdmin
from .serializers import LoginSerializer, MemberSerializer, RegisterSerializer, user_payload
from .tokens import issue_token

User = get_user_model()
audit = logging.getLogger("accounts.audit")


def client_ip(request):
    forwarded = request.headers.get("X-Forwarded-For", "")
    return forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR", "")


def session_response(user, status_code):
    return Response({"token": issue_token(user), "user": user_payload(user)}, status=status_code)


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return JsonResponse({"status": "ok", "service": "identity"})


class RegisterView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        audit.info(
            "Organization %s registered by %s from %s",
            user.membership.organization_id,
            user.get_username(),
            client_ip(request),
        )
        return session_response(user, status.HTTP_201_CREATED)


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            audit.warning(
                "Failed login for %r from %s",
                str(request.data.get("username", ""))[:150],
                client_ip(request),
            )
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        user = serializer.validated_data["user"]
        audit.info("Login of %s from %s", user.get_username(), client_ip(request))
        return session_response(user, status.HTTP_200_OK)


class MeView(APIView):
    def get(self, request):
        return Response(user_payload(request.user))


class MemberListCreateView(generics.ListCreateAPIView):
    serializer_class = MemberSerializer
    permission_classes = [permissions.IsAuthenticated, IsOrganizationAdmin]

    def get_queryset(self):
        return (
            User.objects.filter(membership__organization=self.request.user.membership.organization)
            .select_related("membership")
            .order_by("username")
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["organization"] = self.request.user.membership.organization
        return context

    def perform_create(self, serializer):
        member = serializer.save()
        audit.info(
            "Account %s (%s) created by %s in organization %s",
            member.get_username(),
            member.membership.role,
            self.request.user.get_username(),
            member.membership.organization_id,
        )
