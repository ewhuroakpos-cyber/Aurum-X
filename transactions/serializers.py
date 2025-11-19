from rest_framework import serializers
from .models import Transaction, TransactionDocument


class TransactionDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = TransactionDocument
        fields = ['id', 'document_type', 'title', 'file', 'uploaded_at']
        read_only_fields = ['uploaded_at']


class TransactionSerializer(serializers.ModelSerializer):
    documents = TransactionDocumentSerializer(many=True, read_only=True)
    investor_name = serializers.CharField(source='investor.name', read_only=True)
    processed_by_name = serializers.CharField(source='processed_by.get_full_name', read_only=True)
    
    class Meta:
        model = Transaction
        fields = [
            'id', 'investor', 'investor_name', 'transaction_type', 'status',
            'amount', 'price_per_ounce', 'total_value', 'transaction_fee',
            'storage_fee', 'other_fees', 'source_vault', 'destination_vault',
            'payment_method', 'reference_number', 'notes', 'processed_by',
            'processed_by_name', 'created_at', 'updated_at', 'completed_at',
            'documents'
        ]
        read_only_fields = [
            'created_at', 'updated_at', 'completed_at', 'total_value',
            'processed_by', 'processed_by_name'
        ]


class TransactionCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transaction
        fields = [
            'investor', 'transaction_type', 'amount', 'price_per_ounce',
            'transaction_fee', 'storage_fee', 'other_fees', 'source_vault',
            'destination_vault', 'payment_method', 'reference_number', 'notes'
        ]
    
    def create(self, validated_data):
        # Auto-calculate total value
        amount = validated_data.get('amount')
        price_per_ounce = validated_data.get('price_per_ounce')
        if amount and price_per_ounce:
            validated_data['total_value'] = amount * price_per_ounce
        
        return Transaction.objects.create(**validated_data)


class TransactionUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transaction
        fields = [
            'transaction_type', 'status', 'amount', 'price_per_ounce',
            'transaction_fee', 'storage_fee', 'other_fees', 'source_vault',
            'destination_vault', 'payment_method', 'reference_number', 'notes'
        ]
    
    def update(self, instance, validated_data):
        # Recalculate total value if amount or price changes
        amount = validated_data.get('amount', instance.amount)
        price_per_ounce = validated_data.get('price_per_ounce', instance.price_per_ounce)
        validated_data['total_value'] = amount * price_per_ounce
        
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        
        return instance



