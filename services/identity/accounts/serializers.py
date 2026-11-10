from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers

from .models import Membership, Organization

User = get_user_model()


def user_payload(user):
    membership = user.membership
    organization = membership.organization
    return {
        "id": user.pk,
        "username": user.get_username(),
        "role": membership.role,
        "organization": {
            "id": organization.pk,
            "name": organization.name,
            "plan": organization.plan,
        },
    }


class RegisterSerializer(serializers.Serializer):
    """Sign-up of a new customer: creates the organization and its first admin."""

    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, min_length=8)
    organization_name = serializers.CharField(max_length=120)

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("Ce nom d’utilisateur est déjà pris.")
        return value

    def validate_organization_name(self, value):
        if Organization.objects.filter(name__iexact=value).exists():
            raise serializers.ValidationError("Cette organisation existe déjà.")
        return value

    def validate(self, attrs):
        validate_password(attrs["password"], User(username=attrs["username"]))
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        organization = Organization.objects.create(name=validated_data["organization_name"])
        user = User.objects.create_user(
            username=validated_data["username"],
            password=validated_data["password"],
        )
        Membership.objects.create(
            user=user,
            organization=organization,
            role=Membership.Role.ADMIN,
        )
        return user


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = authenticate(username=attrs["username"], password=attrs["password"])
        if user is None or not hasattr(user, "membership"):
            raise serializers.ValidationError("Identifiants invalides.")
        attrs["user"] = user
        return attrs


class MemberSerializer(serializers.Serializer):
    """Accounts that an organization admin creates for their colleagues."""

    id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, min_length=8)
    role = serializers.ChoiceField(choices=Membership.Role.choices, default=Membership.Role.MEMBER)

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("Ce nom d’utilisateur est déjà pris.")
        return value

    def validate(self, attrs):
        validate_password(attrs["password"], User(username=attrs["username"]))
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data["username"],
            password=validated_data["password"],
        )
        Membership.objects.create(
            user=user,
            organization=self.context["organization"],
            role=validated_data["role"],
        )
        return user

    def to_representation(self, user):
        return {
            "id": user.pk,
            "username": user.get_username(),
            "role": user.membership.role,
        }
