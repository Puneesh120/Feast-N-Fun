from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from support.models import SupportTicket, SupportMessage, AuditLog
from orders.models import Order
from notifications.models import Notification


@login_required
def support_center_view(request):
    if request.method == 'POST':
        subject = request.POST.get('subject', '').strip()
        description = request.POST.get('description', '').strip()
        priority = request.POST.get('priority', SupportTicket.Priority.MEDIUM)
        order_id = request.POST.get('order_id') or None

        if not subject or not description:
            messages.error(request, "Please enter both an issue summary and description.")
            return redirect('support_center')

        if priority not in dict(SupportTicket.Priority.choices):
            priority = SupportTicket.Priority.MEDIUM

        order_obj = None
        if order_id:
            order_obj = Order.objects.filter(id=order_id, customer=request.user).first()

        ticket = SupportTicket.objects.create(
            user=request.user,
            order=order_obj,
            subject=subject,
            description=description,
            priority=priority,
        )
        Notification.objects.create(
            recipient=request.user,
            title=f"Support Ticket #{ticket.id} Opened",
            message=f"We received your request: '{ticket.subject}'. Our team will reply shortly.",
            notification_type=Notification.NotificationType.SYSTEM,
            related_order=order_obj,
            link_url=f"/support/tickets/{ticket.id}/"
        )
        messages.success(request, f"Support Ticket #{ticket.id} submitted! Our care desk will respond soon.")
        return redirect('support_ticket_detail', ticket_id=ticket.id)

    tickets = SupportTicket.objects.filter(user=request.user).select_related('order')
    recent_orders = Order.objects.filter(customer=request.user).order_by('-created_at')[:15]
    return render(request, 'support/support_center.html', {
        'tickets': tickets,
        'recent_orders': recent_orders,
        'priorities': SupportTicket.Priority.choices,
    })


@login_required
def support_ticket_detail_view(request, ticket_id):
    if request.user.is_admin_role():
        ticket = get_object_or_404(SupportTicket, id=ticket_id)
    else:
        ticket = get_object_or_404(SupportTicket, id=ticket_id, user=request.user)

    if request.method == 'POST':
        action = request.POST.get('action', 'reply')
        if action == 'update_status' and request.user.is_admin_role():
            new_status = request.POST.get('status')
            if new_status in dict(SupportTicket.Status.choices):
                old_status = ticket.status
                ticket.status = new_status
                ticket.save(update_fields=['status', 'updated_at'])
                AuditLog.objects.create(
                    user=request.user,
                    action=f"TICKET_STATUS_{old_status}_TO_{new_status}",
                    resource_type="SupportTicket",
                    resource_id=str(ticket.id),
                    details=f"Updated ticket '{ticket.subject}' status to {new_status}",
                )
                Notification.objects.create(
                    recipient=ticket.user,
                    title=f"Support Ticket #{ticket.id} Updated",
                    message=f"Ticket '{ticket.subject}' is now {ticket.get_status_display()}.",
                    notification_type=Notification.NotificationType.SYSTEM,
                    related_order=ticket.order,
                    link_url=f"/support/tickets/{ticket.id}/"
                )
                messages.success(request, f"Ticket status updated to {ticket.get_status_display()}.")
        else:
            msg_text = request.POST.get('message', '').strip()
            if msg_text:
                SupportMessage.objects.create(ticket=ticket, sender=request.user, message=msg_text)
                if request.user.is_admin_role() and ticket.user != request.user:
                    Notification.objects.create(
                        recipient=ticket.user,
                        title=f"New Reply on Ticket #{ticket.id}",
                        message=msg_text[:120],
                        notification_type=Notification.NotificationType.SYSTEM,
                        related_order=ticket.order,
                        link_url=f"/support/tickets/{ticket.id}/"
                    )
                messages.success(request, "Reply posted.")
        return redirect('support_ticket_detail', ticket_id=ticket.id)

    thread = ticket.messages.select_related('sender').all()
    return render(request, 'support/ticket_detail.html', {
        'ticket': ticket,
        'thread': thread,
        'statuses': SupportTicket.Status.choices,
    })
