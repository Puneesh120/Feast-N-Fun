from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from notifications.models import Notification


@login_required
def notification_list_view(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'mark_all_read':
            Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
            messages.success(request, "All notifications marked as read.")
        elif action == 'mark_read':
            notif_id = request.POST.get('notification_id')
            notif = get_object_or_404(Notification, id=notif_id, recipient=request.user)
            notif.mark_as_read()
            if notif.link_url:
                return redirect(notif.link_url)
        return redirect('notification_list')

    notifications_qs = Notification.objects.filter(recipient=request.user).select_related('related_order')[:40]
    unread_count = Notification.objects.filter(recipient=request.user, is_read=False).count()
    return render(request, 'notifications/list.html', {
        'notifications': notifications_qs,
        'unread_count': unread_count,
    })
