from django.core.exceptions import ValidationError
from django.db import transaction

from accounts.models import Profile
from accounts.services import update_profile
from progress.models import WeighIn


def _synchronize_profile_weight(owner):
    profile = Profile.objects.select_for_update().get(user=owner)
    latest = (
        WeighIn.objects.filter(owner=owner)
        .order_by("-measurement_date", "-created_at", "-id")
        .first()
    )
    if latest is not None and profile.current_weight_kg != latest.weight_kg:
        update_profile(profile, {"current_weight_kg": latest.weight_kg})


@transaction.atomic
def create_weigh_in(owner, data):
    weigh_in = WeighIn(owner=owner, **data)
    weigh_in.full_clean()
    weigh_in.save()
    _synchronize_profile_weight(owner)
    return weigh_in


@transaction.atomic
def update_weigh_in(weigh_in, data):
    for field, value in data.items():
        setattr(weigh_in, field, value)
    weigh_in.full_clean()
    weigh_in.save()
    _synchronize_profile_weight(weigh_in.owner)
    return weigh_in


@transaction.atomic
def delete_weigh_in(weigh_in):
    owner = weigh_in.owner
    weigh_in.delete()
    _synchronize_profile_weight(owner)


def validate_date_range(start_date, end_date):
    if start_date is not None and end_date is not None and start_date > end_date:
        raise ValidationError(
            {"date": "La fecha inicial no puede ser posterior a la fecha final."}
        )
