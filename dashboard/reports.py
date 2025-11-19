"""Reports generation utilities for dashboard."""

import csv
import io
from datetime import datetime
from decimal import Decimal

def generate_holdings_csv(portfolio, allocations, current_price):
    """Generate a CSV report of holdings data."""
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write header
    writer.writerow([
        'Holdings Report',
        f'Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}'
    ])
    writer.writerow([])  # Empty row for spacing
    
    # Portfolio Summary
    writer.writerow(['Portfolio Summary'])
    writer.writerow(['Total Holdings', f'{portfolio.total_holdings} oz'])
    writer.writerow(['Total Value', f'${portfolio.total_value_usd:,.2f}'])
    writer.writerow(['Unrealized P&L', f'${portfolio.unrealized_gain_loss:,.2f}'])
    writer.writerow(['Average Cost/oz', f'${portfolio.average_cost_per_ounce:,.2f}'])
    writer.writerow(['Current Gold Price', f'${current_price:,.2f}'])
    writer.writerow([])
    
    # Vault Allocations
    writer.writerow(['Vault Allocations'])
    writer.writerow(['Vault', 'Location', 'Amount (oz)', 'Percentage', 'Market Value', 'Cost Basis', 'Unrealized P&L', 'P&L %'])
    
    for allocation in allocations:
        writer.writerow([
            allocation.vault.name,
            allocation.vault.location,
            f'{allocation.amount:,.8f}',
            f'{allocation.percentage:,.2f}%',
            f'${allocation.computed_market_value:,.2f}',
            f'${allocation.computed_cost_basis:,.2f}',
            f'${allocation.computed_gain_loss:,.2f}',
            f'{allocation.computed_gain_loss_percentage:,.2f}%'
        ])
    
    return output.getvalue()

def generate_holdings_pdf(portfolio, allocations, current_price):
    """Generate a PDF report of holdings data."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.units import inch
    
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    styles = getSampleStyleSheet()
    elements = []
    
    # Title
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Title'],
        fontSize=24,
        spaceAfter=30
    )
    elements.append(Paragraph('Holdings Report', title_style))
    elements.append(Paragraph(f'Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}', styles['Normal']))
    elements.append(Spacer(1, 20))
    
    # Portfolio Summary
    elements.append(Paragraph('Portfolio Summary', styles['Heading1']))
    summary_data = [
        ['Total Holdings:', f'{portfolio.total_holdings} oz'],
        ['Total Value:', f'${portfolio.total_value_usd:,.2f}'],
        ['Unrealized P&L:', f'${portfolio.unrealized_gain_loss:,.2f}'],
        ['Average Cost/oz:', f'${portfolio.average_cost_per_ounce:,.2f}'],
        ['Current Gold Price:', f'${current_price:,.2f}']
    ]
    
    summary_table = Table(summary_data, colWidths=[2*inch, 3*inch])
    summary_table.setStyle(TableStyle([
        ('FONTNAME', (0,0), (-1,-1), 'Helvetica'),
        ('FONTSIZE', (0,0), (-1,-1), 10),
        ('TEXTCOLOR', (0,0), (-1,-1), colors.black),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('GRID', (0,0), (-1,-1), 0.25, colors.gray),
        ('BACKGROUND', (0,0), (0,-1), colors.lightgrey)
    ]))
    elements.append(summary_table)
    elements.append(Spacer(1, 20))
    
    # Vault Allocations
    elements.append(Paragraph('Vault Allocations', styles['Heading1']))
    allocation_data = [['Vault', 'Location', 'Amount (oz)', 'Value', 'P&L']]
    
    for allocation in allocations:
        allocation_data.append([
            allocation.vault.name,
            allocation.vault.location,
            f'{allocation.amount:,.8f}',
            f'${allocation.computed_market_value:,.2f}',
            f'${allocation.computed_gain_loss:,.2f}'
        ])
    
    allocation_table = Table(allocation_data, colWidths=[1.5*inch, 1.5*inch, 1.5*inch, 1.5*inch, 1.5*inch])
    allocation_table.setStyle(TableStyle([
        ('FONTNAME', (0,0), (-1,-1), 'Helvetica'),
        ('FONTSIZE', (0,0), (-1,-1), 10),
        ('TEXTCOLOR', (0,0), (-1,-1), colors.black),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('GRID', (0,0), (-1,-1), 0.25, colors.gray),
        ('BACKGROUND', (0,0), (4,0), colors.lightgrey)
    ]))
    elements.append(allocation_table)
    
    doc.build(elements)
    pdf = buffer.getvalue()
    buffer.close()
    return pdf