from django.contrib.auth import get_user_model
from django.http import JsonResponse
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .permissions import IsOrganizationAdmin
from .serializers import LoginSerializer, MemberSerializer, RegisterSerializer, user_payload
from .tokens import issue_token

User = get_user_model()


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
        return session_response(serializer.save(), status.HTTP_201_CREATED)


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return session_response(serializer.validated_data["user"], status.HTTP_200_OK)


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
