from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse
from datetime import datetime, timedelta, date
from io import BytesIO, StringIO
import csv
import json
from calendar import monthrange
from reportlab.lib.pagesizes import letter, landscape, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from logging_app.models import HourLog
from .models import Report
from users.decorators import intern_required
from users.models import CustomUser


def convert_to_12hour(time_obj):
    """Convert time object to 12-hour format with AM/PM."""
    if not time_obj:
        return ''
    if isinstance(time_obj, str):
        try:
            time_obj = datetime.strptime(time_obj, '%H:%M:%S').time()
        except:
            return time_obj
    return time_obj.strftime('%I:%M %p')


@intern_required
def reports_dashboard(request):
    """View reports dashboard and generate new reports."""
    
    # Get user's reports
    user_reports = Report.objects.filter(intern=request.user)
    
    context = {
        'reports': user_reports,
    }
    return render(request, 'reports/dashboard.html', context)


@intern_required
def generate_daily_report(request):
    """Generate a daily log report (CSV/PDF)."""
    
    if request.method == 'POST':
        report_date = request.POST.get('date')
        report_format = request.POST.get('format', 'csv')
        
        if not report_date:
            messages.error(request, 'Please select a date.')
            return redirect('reports:generate_daily')
        
        try:
            log = HourLog.objects.get(intern=request.user, date=report_date)
            
            if report_format == 'csv':
                return _generate_daily_csv(log)
            elif report_format == 'pdf':
                return _generate_daily_pdf(log)
        except HourLog.DoesNotExist:
            messages.error(request, 'No log found for this date.')
            return redirect('reports:generate_daily')
    
    # Get available dates for dropdown
    available_dates = HourLog.objects.filter(intern=request.user).values_list('date', flat=True).distinct().order_by('-date')
    
    context = {
        'available_dates': available_dates,
    }
    return render(request, 'reports/generate_daily.html', context)


def _generate_daily_csv(log):
    """Generate CSV for a single day's log."""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="daily_log_{log.date}.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['Daily Work Log Report'])
    writer.writerow([])
    writer.writerow(['Employee Name:', log.intern.get_full_name()])
    writer.writerow(['Date:', log.date])
    writer.writerow([])
    writer.writerow(['Time In:', log.time_in])
    writer.writerow(['Time Out:', log.time_out])
    writer.writerow(['Total Hours:', log.total_hours()])
    writer.writerow([])
    writer.writerow(['Task Description:'])
    writer.writerow([log.description])
    
    return response


def _generate_daily_pdf(log):
    """Generate PDF for a single day's log."""
    # Placeholder for PDF generation
    # In a real implementation, you would use reportlab or weasyprint
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="daily_log_{log.date}.pdf"'
    response.write(b'PDF generation coming soon...')
    return response


@intern_required
def generate_summary_report(request):
    """Generate a summary report for a date range."""
    
    if request.method == 'POST':
        start_date = request.POST.get('start_date')
        end_date = request.POST.get('end_date')
        report_format = request.POST.get('format', 'csv')
        
        if not start_date or not end_date:
            messages.error(request, 'Please select both start and end dates.')
            return redirect('reports:generate_summary')
        
        logs = HourLog.objects.filter(
            intern=request.user,
            date__gte=start_date,
            date__lte=end_date,
            status='approved'
        ).order_by('date')
        
        if report_format == 'csv':
            return _generate_summary_csv(request.user, logs, start_date, end_date)
        elif report_format == 'pdf':
            return _generate_summary_pdf(request.user, logs, start_date, end_date)
    
    context = {}
    return render(request, 'reports/generate_summary.html', context)


def _generate_summary_csv(user, logs, start_date, end_date):
    """Generate CSV summary report."""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="summary_report_{start_date}_to_{end_date}.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['Internship Hours Summary Report'])
    writer.writerow([])
    writer.writerow(['Employee Name:', user.get_full_name()])
    writer.writerow(['Report Period:', f'{start_date} to {end_date}'])
    writer.writerow([])
    writer.writerow(['Date', 'Time In', 'Time Out', 'Hours', 'Description'])
    
    total_hours = 0
    for log in logs:
        hours = log.total_hours()
        total_hours += hours
        writer.writerow([
            log.date,
            log.time_in,
            log.time_out,
            hours,
            log.description[:50]  # Truncate for readability
        ])
    
    writer.writerow([])
    writer.writerow(['Total Hours:', total_hours])
    
    return response


def _generate_summary_pdf(user, logs, start_date, end_date):
    """Generate PDF summary report."""
    # Placeholder for PDF generation
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="summary_report_{start_date}_to_{end_date}.pdf"'
    response.write(b'PDF generation coming soon...')
    return response


@intern_required
def generate_timesheet(request):
    """Generate a monthly timesheet."""
    
    if request.method == 'POST':
        year = int(request.POST.get('year', date.today().year))
        month = int(request.POST.get('month', date.today().month))
        report_format = request.POST.get('format', 'pdf')
        
        if report_format == 'csv':
            return _generate_timesheet_csv(request.user, year, month)
        elif report_format == 'pdf':
            return _generate_timesheet_pdf(request.user, year, month)
    
    # Get current year and month for defaults
    today = date.today()
    years = list(range(today.year - 5, today.year + 1))
    months = [(i, datetime(today.year, i, 1).strftime('%B')) for i in range(1, 13)]
    
    context = {
        'years': years,
        'months': months,
        'current_year': today.year,
        'current_month': today.month,
    }
    return render(request, 'reports/generate_timesheet.html', context)


def _generate_timesheet_csv(user, year, month):
    """Generate CSV timesheet format."""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="timesheet_{year}_{month:02d}.csv"'
    
    writer = csv.writer(response)
    
    # Header info
    writer.writerow(['TIMESHEET'])
    writer.writerow([])
    writer.writerow(['Name:', user.get_full_name()])
    
    # Get user's profile info if available
    try:
        profile = user.internprofile
        writer.writerow(['Department:', profile.department or 'N/A'])
        writer.writerow(['Position:', profile.position or 'N/A'])
    except:
        writer.writerow(['Department:', 'N/A'])
        writer.writerow(['Position:', 'N/A'])
    
    # Month and year
    month_name = datetime(year, month, 1).strftime('%B')
    writer.writerow(['Month:', f'{month_name} {year}'])
    writer.writerow([])
    
    # Get all logs for this month
    start_date = date(year, month, 1)
    _, last_day = monthrange(year, month)
    end_date = date(year, month, last_day)
    
    logs = HourLog.objects.filter(
        intern=user,
        date__gte=start_date,
        date__lte=end_date
    ).order_by('date')
    
    # Create a dictionary for quick lookup
    logs_dict = {log.date: log for log in logs}
    
    # Table headers
    writer.writerow(['Day', 'Date', 'Time In (AM)', 'Time Out (AM)', 'Time In (PM)', 'Time Out (PM)', 'Total Hours', 'Signature'])
    
    # Populate timesheet rows
    total_hours = 0
    for day in range(1, last_day + 1):
        current_date = date(year, month, day)
        log = logs_dict.get(current_date)
        
        if log:
            if log.logging_mode == 'split':
                time_in_am = log.time_in or ''
                time_out_am = log.time_out or ''
                time_in_pm = log.time_in_afternoon or ''
                time_out_pm = log.time_out_afternoon or ''
            else:  # single mode
                time_in_am = log.time_in or ''
                time_out_am = log.time_out or ''
                time_in_pm = ''
                time_out_pm = ''
            
            hours = log.total_hours()
            total_hours += hours
            
            writer.writerow([
                day,
                current_date.strftime('%m/%d/%Y'),
                time_in_am,
                time_out_am,
                time_in_pm,
                time_out_pm,
                round(hours, 2),
                ''
            ])
        else:
            writer.writerow([
                day,
                current_date.strftime('%m/%d/%Y'),
                '', '', '', '',
                '',
                ''
            ])
    
    # Total row
    writer.writerow([])
    writer.writerow(['Total Hours:', '', '', '', '', '', round(total_hours, 2), ''])
    writer.writerow([])
    writer.writerow(["Intern's Signature:", '', 'Date:', ''])
    writer.writerow(["Supervisor's Signature:", '', 'Date:', ''])
    
    return response


def _generate_timesheet_html(user, year, month):
    """Generate HTML timesheet that can be printed."""
    start_date = date(year, month, 1)
    _, last_day = monthrange(year, month)
    end_date = date(year, month, last_day)
    
    logs = HourLog.objects.filter(
        intern=user,
        date__gte=start_date,
        date__lte=end_date
    ).order_by('date')
    
    # Create a dictionary for quick lookup
    logs_dict = {log.date: log for log in logs}
    
    # Get user profile info
    try:
        profile = user.internprofile
        department = profile.department or 'N/A'
        position = profile.position or 'N/A'
    except:
        department = 'N/A'
        position = 'N/A'
    
    # Prepare timesheet data
    month_name = datetime(year, month, 1).strftime('%B')
    timesheet_data = []
    total_hours = 0
    
    for day in range(1, last_day + 1):
        current_date = date(year, month, day)
        log = logs_dict.get(current_date)
        
        if log:
            if log.logging_mode == 'split':
                time_in_am = str(log.time_in or '')
                time_out_am = str(log.time_out or '')
                time_in_pm = str(log.time_in_afternoon or '')
                time_out_pm = str(log.time_out_afternoon or '')
            else:
                time_in_am = str(log.time_in or '')
                time_out_am = str(log.time_out or '')
                time_in_pm = ''
                time_out_pm = ''
            
            hours = log.total_hours()
            total_hours += hours
            
            timesheet_data.append({
                'day': day,
                'time_in_am': time_in_am,
                'time_out_am': time_out_am,
                'time_in_pm': time_in_pm,
                'time_out_pm': time_out_pm,
                'total_hours': round(hours, 2),
            })
        else:
            timesheet_data.append({
                'day': day,
                'time_in_am': '',
                'time_out_am': '',
                'time_in_pm': '',
                'time_out_pm': '',
                'total_hours': '',
            })
    
    context = {
        'user': user,
        'month': month_name,
        'year': year,
        'department': department,
        'position': position,
        'total_hours': round(total_hours, 2),
        'timesheet_data': timesheet_data,
    }
    
    return render(request, 'reports/timesheet_view.html', context)


def _generate_timesheet_pdf(user, year, month):
    """Generate PDF timesheet format using reportlab - A4 size with 2 pages (days 1-15 and 16-31)."""
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="timesheet_{user.id}_{year}_{month:02d}.pdf"'
    
    # Create PDF document with A4 size
    doc = SimpleDocTemplate(response, pagesize=A4, topMargin=0.4*inch, bottomMargin=0.4*inch, leftMargin=0.4*inch, rightMargin=0.4*inch)
    story = []
    
    # Get user profile info
    try:
        profile = user.internprofile
        department = profile.department or 'N/A'
        position = getattr(profile, 'position', 'N/A') or 'N/A'
    except:
        department = 'N/A'
        position = 'N/A'
    
    # Prepare timesheet data
    start_date = date(year, month, 1)
    _, last_day = monthrange(year, month)
    end_date = date(year, month, last_day)
    
    logs = HourLog.objects.filter(
        intern=user,
        date__gte=start_date,
        date__lte=end_date
    ).order_by('date')
    
    logs_dict = {log.date: log for log in logs}
    month_name = datetime(year, month, 1).strftime('%B')
    
    # Styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Normal'],
        fontSize=14,
        textColor=colors.black,
        spaceAfter=6,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    header_style = ParagraphStyle(
        'HeaderStyle',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.black,
        fontName='Helvetica'
    )
    
    # Helper function to create a page
    def create_page(story, start_day, end_day, is_page2=False):
        # Title
        story.append(Paragraph('INTERNSHIP TIMESHEET', title_style))
        story.append(Spacer(1, 0.08*inch))
        
        # Header Info Table (compact)
        header_data = [
            ['Name:', user.get_full_name(), 'Month:', f'{month_name} {year}'],
            ['Department:', department, 'Total:', ''],
        ]
        
        header_table = Table(header_data, colWidths=[0.8*inch, 2*inch, 0.8*inch, 1.5*inch])
        header_table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('FONT', (0, 0), (-1, -1), 'Helvetica', 8),
            ('FONT', (0, 0), (0, -1), 'Helvetica-Bold', 8),
            ('FONT', (2, 0), (2, -1), 'Helvetica-Bold', 8),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))
        story.append(header_table)
        story.append(Spacer(1, 0.08*inch))
        
        # Main timesheet table (days)
        table_data = [
            ['Days', 'In', 'Out', 'In', 'Out', 'Total', 'Signature'],
            ['', 'AM', 'AM', 'PM', 'PM', 'Hours', ''],
        ]
        
        total_hours = 0
        for day in range(start_day, end_day + 1):
            current_date = date(year, month, day)
            log = logs_dict.get(current_date)
            
            if log:
                if log.logging_mode == 'split':
                    time_in_am = convert_to_12hour(log.time_in or '')
                    time_out_am = convert_to_12hour(log.time_out or '')
                    time_in_pm = convert_to_12hour(log.time_in_afternoon or '')
                    time_out_pm = convert_to_12hour(log.time_out_afternoon or '')
                else:
                    time_in_am = convert_to_12hour(log.time_in or '')
                    time_out_am = convert_to_12hour(log.time_out or '')
                    time_in_pm = ''
                    time_out_pm = ''
                
                hours = log.total_hours()
                total_hours += hours
                
                table_data.append([
                    str(day),
                    time_in_am,
                    time_out_am,
                    time_in_pm,
                    time_out_pm,
                    str(round(hours, 2)),
                    '',
                ])
            else:
                table_data.append([str(day), '', '', '', '', '', ''])
        
        # Add total row
        table_data.append(['', '', '', '', 'TOTAL:', str(round(total_hours, 2)), ''])
        
        # Create main table
        timesheet_table = Table(table_data, colWidths=[0.5*inch, 0.9*inch, 0.9*inch, 0.9*inch, 0.9*inch, 0.7*inch, 0.9*inch])
        timesheet_table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('FONT', (0, 0), (-1, 1), 'Helvetica-Bold', 8),
            ('FONT', (0, 2), (-1, -2), 'Helvetica', 7),
            ('FONT', (0, -1), (-1, -1), 'Helvetica-Bold', 8),
            ('BACKGROUND', (0, 0), (-1, 1), colors.HexColor('#E5E5E5')),
            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#E5E5E5')),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('HEIGHT', (0, 2), (-1, -2), 0.25*inch),
            ('HEIGHT', (0, -1), (-1, -1), 0.25*inch),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        
        story.append(timesheet_table)
        story.append(Spacer(1, 0.1*inch))
        
        # Signature section
        sig_data = [
            ["Intern's Signature", 'Date', "Supervisor's Signature", 'Date'],
            ['', '', '', ''],
        ]
        
        sig_table = Table(sig_data, colWidths=[1.5*inch, 1*inch, 1.5*inch, 1*inch])
        sig_table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('FONT', (0, 0), (-1, 0), 'Helvetica-Bold', 8),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('HEIGHT', (0, 1), (-1, 1), 0.3*inch),
            ('TOPPADDING', (0, 0), (-1, 0), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        
        story.append(sig_table)
        
        return story
    
    # Page 1: Days 1-15
    story = create_page(story, 1, min(15, last_day))
    
    # Add page break if month has more than 15 days
    if last_day > 15:
        story.append(PageBreak())
        # Page 2: Days 16-31
        story = create_page(story, 16, last_day)
    
    # Build PDF
    doc.build(story)
    return response


@login_required
def view_report(request, pk):
    """View a previously generated report."""
    report = get_object_or_404(Report, pk=pk)
    
    if report.intern != request.user and not request.user.is_admin():
        messages.error(request, 'You do not have permission to view this report.')
        return redirect('dashboard')
    
    context = {'report': report}
    return render(request, 'reports/view_report.html', context)
