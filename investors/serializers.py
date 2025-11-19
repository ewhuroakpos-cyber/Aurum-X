from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Investor, InvestorProfile, InvestorDocument


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'is_active']


class InvestorDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvestorDocument
        fields = [
            'id', 'document_type', 'title', 'file', 'uploaded_at',
            'is_verified', 'verified_by', 'verified_at'
        ]
        read_only_fields = ['uploaded_at', 'verified_by', 'verified_at']


class InvestorProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvestorProfile
        fields = [
            'id', 'company', 'job_title', 'industry', 'investment_goals',
            'preferred_vault_locations', 'minimum_investment', 'maximum_investment',
            'preferred_contact_method', 'newsletter_subscription', 'notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class InvestorSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    profile = InvestorProfileSerializer(read_only=True)
    documents = InvestorDocumentSerializer(many=True, read_only=True)
    
    class Meta:
        model = Investor
        fields = [
            'id', 'user', 'name', 'email', 'phone', 'investor_type', 'status',
            'total_portfolio_value', 'kyc_verified', 'aml_verified',
            'accreditation_verified', 'country', 'risk_tolerance',
            'created_at', 'updated_at', 'last_login', 'profile', 'documents'
        ]
        read_only_fields = [
            'created_at', 'updated_at', 'last_login', 'user', 'profile', 'documents'
        ]


class InvestorCreateSerializer(serializers.ModelSerializer):
    profile = InvestorProfileSerializer(required=False)
    
    class Meta:
        model = Investor
        fields = [
            'name', 'email', 'phone', 'investor_type', 'country', 'risk_tolerance',
            'total_portfolio_value', 'profile'
        ]
    
    def create(self, validated_data):
        profile_data = validated_data.pop('profile', None)
        investor = Investor.objects.create(**validated_data)
        
        if profile_data:
            InvestorProfile.objects.create(investor=investor, **profile_data)
        
        return investor


class InvestorUpdateSerializer(serializers.ModelSerializer):
    profile = InvestorProfileSerializer(required=False)
    
    class Meta:
        model = Investor
        fields = [
            'name', 'phone', 'investor_type', 'status', 'country', 'risk_tolerance',
            'total_portfolio_value', 'kyc_verified', 'aml_verified',
            'accreditation_verified', 'profile'
        ]
    
    def update(self, instance, validated_data):
        profile_data = validated_data.pop('profile', None)
        
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        
        if profile_data:
            profile, created = InvestorProfile.objects.get_or_create(
                investor=instance,
                defaults=profile_data
            )
            if not created:
                for attr, value in profile_data.items():
                    setattr(profile, attr, value)
                profile.save()
        
        return instance



