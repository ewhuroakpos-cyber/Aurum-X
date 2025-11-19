from rest_framework import serializers
from .models import Vault, Portfolio, PortfolioAllocation, PortfolioPerformance


class VaultSerializer(serializers.ModelSerializer):
    utilization_percentage = serializers.ReadOnlyField()
    available_capacity = serializers.ReadOnlyField()
    
    class Meta:
        model = Vault
        fields = [
            'id', 'name', 'vault_type', 'location', 'country',
            'total_capacity', 'current_holdings', 'available_capacity',
            'utilization_percentage', 'monthly_storage_fee_per_ounce',
            'insurance_covered', 'audit_frequency', 'last_audit',
            'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at', 'current_holdings']


class PortfolioAllocationSerializer(serializers.ModelSerializer):
    vault_name = serializers.CharField(source='vault.name', read_only=True)
    vault_type = serializers.CharField(source='vault.vault_type', read_only=True)
    vault_location = serializers.CharField(source='vault.location', read_only=True)
    
    class Meta:
        model = PortfolioAllocation
        fields = [
            'id', 'vault', 'vault_name', 'vault_type', 'vault_location',
            'amount', 'percentage', 'average_cost_per_ounce', 'current_value',
            'is_active', 'allocated_at', 'updated_at'
        ]
        read_only_fields = ['allocated_at', 'updated_at', 'current_value']


class PortfolioPerformanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = PortfolioPerformance
        fields = [
            'id', 'date', 'total_value', 'total_holdings', 'gold_price',
            'daily_return', 'cumulative_return', 'created_at'
        ]
        read_only_fields = ['created_at']


class PortfolioSerializer(serializers.ModelSerializer):
    investor_name = serializers.CharField(source='investor.name', read_only=True)
    investor_email = serializers.CharField(source='investor.email', read_only=True)
    allocations = PortfolioAllocationSerializer(many=True, read_only=True)
    performance_history = PortfolioPerformanceSerializer(many=True, read_only=True)
    total_return_percentage = serializers.ReadOnlyField()
    
    class Meta:
        model = Portfolio
        fields = [
            'id', 'investor', 'investor_name', 'investor_email',
            'total_holdings', 'total_value_usd', 'average_cost_per_ounce',
            'unrealized_gain_loss', 'realized_gain_loss', 'total_return_percentage',
            'last_valuation', 'created_at', 'updated_at', 'allocations', 'performance_history'
        ]
        read_only_fields = [
            'created_at', 'updated_at', 'total_return_percentage'
        ]


class PortfolioCreateSerializer(serializers.ModelSerializer):
    allocations = PortfolioAllocationSerializer(many=True, required=False)
    
    class Meta:
        model = Portfolio
        fields = [
            'investor', 'total_holdings', 'total_value_usd',
            'average_cost_per_ounce', 'unrealized_gain_loss', 'realized_gain_loss',
            'allocations'
        ]
    
    def create(self, validated_data):
        allocations_data = validated_data.pop('allocations', [])
        portfolio = Portfolio.objects.create(**validated_data)
        
        for allocation_data in allocations_data:
            PortfolioAllocation.objects.create(portfolio=portfolio, **allocation_data)
        
        return portfolio


class PortfolioUpdateSerializer(serializers.ModelSerializer):
    allocations = PortfolioAllocationSerializer(many=True, required=False)
    
    class Meta:
        model = Portfolio
        fields = [
            'total_holdings', 'total_value_usd', 'average_cost_per_ounce',
            'unrealized_gain_loss', 'realized_gain_loss', 'last_valuation',
            'allocations'
        ]
    
    def update(self, instance, validated_data):
        allocations_data = validated_data.pop('allocations', None)
        
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        
        if allocations_data is not None:
            # Update allocations
            instance.allocations.all().delete()
            for allocation_data in allocations_data:
                PortfolioAllocation.objects.create(portfolio=instance, **allocation_data)
        
        return instance




