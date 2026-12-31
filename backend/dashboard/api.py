from datetime import date as Date

from django.http import HttpRequest
from django.utils import timezone
from ninja import Router

from dashboard.services import daily_summary

router = Router()


@router.get("/daily")
def get_daily_dashboard(request: HttpRequest, date: Date = None):
    selected_date = date or timezone.localdate()
    return daily_summary(request.auth, selected_date)
