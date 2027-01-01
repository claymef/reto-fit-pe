from datetime import timedelta
from decimal import Decimal
from math import ceil

from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils import timezone

from accounts.models import Profile
from dashboard.services import daily_summary
from nutrition.models import MealItem
from training.models import ExerciseSession

from arena.models import (
    ArenaEvent,
    ArenaParticipant,
    BattleArena,
    Friendship,
    InAppNotification,
    WarriorProfile,
    WarriorMedal,
    generate_friend_code,
)


class ArenaServiceError(Exception):
    def __init__(self, status, code, message):
        self.status = status
        self.code = code
        self.message = message
        super().__init__(message)


CIVILIZATION_CATALOG = (
    {
        "value": "ROME",
        "label": "Roma",
        "description": "Disciplina y estrategia de las legiones.",
        "archetypes": (
            {"value": "GLADIATOR", "label": "Gladiador", "description": "Fuerza y valor en la arena."},
            {"value": "CENTURION", "label": "Centurión", "description": "Liderazgo y táctica romana."},
        ),
    },
    {
        "value": "GREECE",
        "label": "Grecia",
        "description": "Sabiduría, equilibrio y coraje helénico.",
        "archetypes": (
            {"value": "SPARTAN", "label": "Espartano", "description": "Resistencia forjada en Esparta."},
            {"value": "ATHENA", "label": "Estratega de Atenea", "description": "Ingenio guiado por la sabiduría."},
        ),
    },
    {
        "value": "EGYPT",
        "label": "Egipto",
        "description": "Legado eterno del Nilo y sus guardianes.",
        "archetypes": (
            {"value": "PHARAOH", "label": "Faraón", "description": "Autoridad y esplendor del reino."},
            {"value": "ANUBIS", "label": "Guardián de Anubis", "description": "Protector del camino y el equilibrio."},
        ),
    },
    {
        "value": "INCA",
        "label": "Inca",
        "description": "Ingenio andino, legado solar y caminos de altura.",
        "archetypes": (
            {"value": "AUCA_RUNA", "label": "Guerrero Inca", "description": "Valor al servicio del Tahuantinsuyo."},
            {"value": "CHASQUI", "label": "Chasqui de los Andes", "description": "Velocidad y constancia entre montañas."},
        ),
    },
    {
        "value": "AZTEC",
        "label": "Azteca",
        "description": "Determinación y fuerza de los pueblos mexicas.",
        "archetypes": (
            {"value": "EAGLE_WARRIOR", "label": "Guerrero Águila", "description": "Visión y audacia desde las alturas."},
            {"value": "JAGUAR_WARRIOR", "label": "Guerrero Jaguar", "description": "Agilidad y poder en la batalla."},
        ),
    },
    {
        "value": "NORSE",
        "label": "Nórdica",
        "description": "Resiliencia y coraje de las sagas del norte.",
        "archetypes": (
            {"value": "BERSERKER", "label": "Berserker", "description": "Ímpetu y tenacidad indomable."},
            {"value": "VALKYRIE", "label": "Valquiria", "description": "Firmeza y determinación legendarias."},
        ),
    },
)
CIVILIZATION_VALUES = {item["value"] for item in CIVILIZATION_CATALOG}
ARCHETYPES_BY_CIVILIZATION = {
    item["value"]: {archetype["value"] for archetype in item["archetypes"]}
    for item in CIVILIZATION_CATALOG
}
DEFAULT_ARCHETYPE_BY_CIVILIZATION = {
    "ROME": "GLADIATOR",
    "GREECE": "SPARTAN",
    "EGYPT": "PHARAOH",
    "INCA": "AUCA_RUNA",
    "AZTEC": "EAGLE_WARRIOR",
    "NORSE": "BERSERKER",
}

MEDAL_CATALOG = {
    "FIRST_BLOOD": {
        "title": "Primera sangre",
        "description": "Completa tu primera Arena de Batalla.",
        "tier": WarriorMedal.Tier.BRONZE,
        "icon": "swords",
        "requirement": "Completa una Arena de Batalla.",
    },
    "DUELIST_VICTOR": {
        "title": "Vencedor del duelo",
        "description": "Gana tu primer Duelo 1 vs 1.",
        "tier": WarriorMedal.Tier.BRONZE,
        "icon": "crossed-swords",
        "requirement": "Gana un Duelo 1 vs 1.",
    },
    "COLISEUM_CHAMPION": {
        "title": "Campeón del Coliseo",
        "description": "Gana una Arena Grupal.",
        "tier": WarriorMedal.Tier.SILVER,
        "icon": "laurel",
        "requirement": "Gana una Arena de Coliseo Grupal.",
    },
    "BEAST_SLAYER": {
        "title": "Matabestias",
        "description": "Derrota a tu primer Jefe Cooperativo.",
        "tier": WarriorMedal.Tier.SILVER,
        "icon": "beast",
        "requirement": "Derrota a un Jefe Cooperativo.",
    },
    "TRIPLE_CROWN": {
        "title": "Triple corona",
        "description": "Acumula 3 victorias en batallas.",
        "tier": WarriorMedal.Tier.GOLD,
        "icon": "crown",
        "requirement": "Gana tres batallas.",
    },
    "TITAN_OUTPUT": {
        "title": "Fuerza de titán",
        "description": "Supera 2,500 kcal activas o 300 minutos en una Arena.",
        "tier": WarriorMedal.Tier.GOLD,
        "icon": "flame",
        "requirement": "Supera 2,500 kcal activas o 300 minutos en una Arena.",
    },
    "IRON_PRECISION": {
        "title": "Precisión de hierro",
        "description": "Alcanza 500 puntos de Precisión Calórica respetando el piso saludable.",
        "tier": WarriorMedal.Tier.SILVER,
        "icon": "target",
        "requirement": "Alcanza 500 puntos en Precisión Calórica; los días bajo 1,200 kcal no suman.",
    },
    "RELENTLESS_CONSISTENCY": {
        "title": "Constancia implacable",
        "description": "Registra actividad todos los días en una Arena de 7 días o más.",
        "tier": WarriorMedal.Tier.SILVER,
        "icon": "calendar-check",
        "requirement": "Completa el 100% de los días de una Arena de al menos 7 días.",
    },
    "UNDERDOG_VICTOR": {
        "title": "Contra Todo Pronóstico",
        "description": "Gana una Guerra de Escuadrones en inferioridad numérica.",
        "tier": WarriorMedal.Tier.GOLD,
        "icon": "shield",
        "requirement": "Gana una Guerra de Escuadrones con menos guerreros unidos que el rival.",
    },
    "SQUAD_MVP": {
        "title": "Estandarte del Escuadrón",
        "description": "Termina como MVP individual de una Guerra de Escuadrones.",
        "tier": WarriorMedal.Tier.SILVER,
        "icon": "star",
        "requirement": "Obtén el puntaje individual más alto en una Guerra de Escuadrones.",
    },
    "GOD_SLAYER": {
        "title": "Matadioses",
        "description": "Derrota a un Jefe Nivel Dios.",
        "tier": WarriorMedal.Tier.MYTHIC,
        "icon": "star",
        "requirement": "Derrota a un Jefe Nivel Dios.",
    },
    "PANTHEON_CONQUEROR": {
        "title": "Conquistador del panteón",
        "description": "Derrota a tres jefes cooperativos.",
        "tier": WarriorMedal.Tier.MYTHIC,
        "icon": "crown",
        "requirement": "Derrota a tres jefes cooperativos.",
    },
    "TITAN_CHALLENGER": {
        "title": "Desafiante Titán",
        "description": "Completa una batalla Titán alcanzando el objetivo de esfuerzo.",
        "tier": WarriorMedal.Tier.GOLD,
        "icon": "shield",
        "requirement": "Alcanza el objetivo de esfuerzo en una batalla de dificultad Titán.",
    },
}

GOD_UNLOCK_THRESHOLD = 3
DIFFICULTY_MULTIPLIERS = {
    BattleArena.Difficulty.WARRIOR: Decimal("1.0"),
    BattleArena.Difficulty.ELITE: Decimal("1.35"),
    BattleArena.Difficulty.TITAN: Decimal("1.70"),
}
DIFFICULTY_XP_MULTIPLIERS = {
    BattleArena.Difficulty.WARRIOR: Decimal("1.0"),
    BattleArena.Difficulty.ELITE: Decimal("1.25"),
    BattleArena.Difficulty.TITAN: Decimal("1.5"),
}
DIFFICULTY_XP_BONUSES = {
    BattleArena.Difficulty.WARRIOR: 50,
    BattleArena.Difficulty.ELITE: 75,
    BattleArena.Difficulty.TITAN: 100,
}
DIFFICULTY_REFERENCE_TARGETS = {
    BattleArena.Difficulty.WARRIOR: {
        BattleArena.Metric.ACTIVE_KCAL: 450,
        BattleArena.Metric.WORKOUT_MINUTES: 45,
        BattleArena.Metric.CALORIE_PRECISION: 80,
        BattleArena.Metric.CONSISTENCY_DAYS: 85,
    },
    BattleArena.Difficulty.ELITE: {
        BattleArena.Metric.ACTIVE_KCAL: 605,
        BattleArena.Metric.WORKOUT_MINUTES: 60,
        BattleArena.Metric.CALORIE_PRECISION: 90,
        BattleArena.Metric.CONSISTENCY_DAYS: 95,
    },
    BattleArena.Difficulty.TITAN: {
        BattleArena.Metric.ACTIVE_KCAL: 765,
        BattleArena.Metric.WORKOUT_MINUTES: 75,
        BattleArena.Metric.CALORIE_PRECISION: 95,
        BattleArena.Metric.CONSISTENCY_DAYS: 100,
    },
}
BOSS_CATALOG = {
    "COLOSSUS": {
        "code": "COLOSSUS",
        "name": "Coloso de Rodas",
        "civilization": "GREECE",
        "tier": BattleArena.BossTier.BEAST,
        "title_epithet": "El Guardián de Bronce",
        "lore_short": "Un coloso antiguo que protege la entrada del puerto.",
        "hp_multiplier": Decimal("1.00"),
        "xp_bonus": 0,
        "unlock_requirement": "Disponible desde el día 1.",
    },
    "MINOTAUR": {
        "code": "MINOTAUR",
        "name": "Minotauro de Creta",
        "civilization": "GREECE",
        "tier": BattleArena.BossTier.BEAST,
        "title_epithet": "Señor del Laberinto",
        "lore_short": "La bestia de Creta aguarda al final de incontables pasillos.",
        "hp_multiplier": Decimal("1.05"),
        "xp_bonus": 0,
        "unlock_requirement": "Disponible desde el día 1.",
    },
    "SPHINX": {
        "code": "SPHINX",
        "name": "Esfinge de Giza",
        "civilization": "EGYPT",
        "tier": BattleArena.BossTier.BEAST,
        "title_epithet": "La Guardiana del Enigma",
        "lore_short": "Su acertijo protege las arenas bajo el sol del desierto.",
        "hp_multiplier": Decimal("1.10"),
        "xp_bonus": 0,
        "unlock_requirement": "Disponible desde el día 1.",
    },
    "AMARU": {
        "code": "AMARU",
        "name": "Amaru de los Andes",
        "civilization": "INCA",
        "tier": BattleArena.BossTier.BEAST,
        "title_epithet": "La Serpiente Alada",
        "lore_short": "Una criatura celeste que custodia los caminos de montaña.",
        "hp_multiplier": Decimal("1.08"),
        "xp_bonus": 0,
        "unlock_requirement": "Disponible desde el día 1.",
    },
    "CIPACTLI": {
        "code": "CIPACTLI",
        "name": "Cipactli Primordial",
        "civilization": "AZTEC",
        "tier": BattleArena.BossTier.BEAST,
        "title_epithet": "La Bestia del Primer Sol",
        "lore_short": "El antiguo monstruo emerge de las aguas primordiales.",
        "hp_multiplier": Decimal("1.15"),
        "xp_bonus": 0,
        "unlock_requirement": "Disponible desde el día 1.",
    },
    "FENRIR": {
        "code": "FENRIR",
        "name": "Fenrir el Devorador",
        "civilization": "NORSE",
        "tier": BattleArena.BossTier.BEAST,
        "title_epithet": "El Lobo de las Runas",
        "lore_short": "El lobo encadenado desafía a quienes buscan el Ragnarök.",
        "hp_multiplier": Decimal("1.12"),
        "xp_bonus": 0,
        "unlock_requirement": "Disponible desde el día 1.",
    },
    "SUPAY": {
        "code": "SUPAY",
        "name": "Supay / Inti de Fuego",
        "civilization": "INCA",
        "tier": BattleArena.BossTier.GOD,
        "title_epithet": "El Sol del Uku Pacha",
        "lore_short": "El señor del inframundo andino se alza entre llamas solares.",
        "hp_multiplier": Decimal("1.50"),
        "xp_bonus": 140,
        "unlock_requirement": "Derrota 3 jefes cooperativos.",
    },
    "HUITZILOPOCHTLI": {
        "code": "HUITZILOPOCHTLI",
        "name": "Huitzilopochtli",
        "civilization": "AZTEC",
        "tier": BattleArena.BossTier.GOD,
        "title_epithet": "El Colibrí del Sur",
        "lore_short": "El dios solar mexica convoca el fuego de una nueva era.",
        "hp_multiplier": Decimal("1.60"),
        "xp_bonus": 140,
        "unlock_requirement": "Derrota 3 jefes cooperativos.",
    },
    "ARES": {
        "code": "ARES",
        "name": "Ares, Dios de la Guerra",
        "civilization": "GREECE",
        "tier": BattleArena.BossTier.GOD,
        "title_epithet": "El Inquebrantable",
        "lore_short": "El dios griego pone a prueba la voluntad de cada escuadrón.",
        "hp_multiplier": Decimal("1.55"),
        "xp_bonus": 140,
        "unlock_requirement": "Derrota 3 jefes cooperativos.",
    },
    "RA_SUPREME": {
        "code": "RA_SUPREME",
        "name": "Ra Supremo",
        "civilization": "EGYPT",
        "tier": BattleArena.BossTier.GOD,
        "title_epithet": "El Disco Solar Eterno",
        "lore_short": "El soberano celeste ilumina la batalla con su poder absoluto.",
        "hp_multiplier": Decimal("1.65"),
        "xp_bonus": 140,
        "unlock_requirement": "Derrota 3 jefes cooperativos.",
    },
}
GOD_BOSS_CODES = {
    code for code, details in BOSS_CATALOG.items()
    if details["tier"] == BattleArena.BossTier.GOD
}

def _display_name_for(user):
    profile = Profile.objects.filter(user=user).only("full_name").first()
    display_name = profile.full_name.strip() if profile else ""
    if not display_name:
        display_name = (user.email.partition("@")[0] or "Guerrero").strip()
    return display_name[:80]


def get_warrior_profile(user):
    for _ in range(10):
        try:
            with transaction.atomic():
                warrior, _ = WarriorProfile.objects.get_or_create(
                    user=user,
                    defaults={
                        "friend_code": generate_friend_code(),
                        "display_name": _display_name_for(user),
                    },
                )
            return warrior
        except IntegrityError:
            existing = WarriorProfile.objects.filter(user=user).first()
            if existing is not None:
                return existing
    raise RuntimeError("No se pudo asignar un código de amigo único.")


def _create_notification(recipient, actor, kind, title, body, payload):
    notification = InAppNotification.objects.create(
        recipient=recipient,
        actor=actor,
        kind=kind,
        title=title,
        body=body[:280],
        payload=payload,
    )
    from arena.push import dispatch_notification_push

    transaction.on_commit(
        lambda notification_id=notification.id: dispatch_notification_push(
            notification_id
        )
    )
    return notification


def _notify_friend_accepted(friendship, recipient, actor):
    actor_name = get_warrior_profile(actor).display_name
    return _create_notification(
        recipient=recipient,
        actor=actor,
        kind=InAppNotification.Kind.FRIEND_ACCEPTED,
        title="Solicitud de amistad aceptada",
        body=f"{actor_name} aceptó tu solicitud de amistad.",
        payload={"friendship_id": friendship.id},
    )


def _existing_request_response(friendship, requester, addressee):
    if friendship.status == Friendship.Status.ACCEPTED:
        raise ArenaServiceError(
            409, "amistad_existente", "Ya forman parte del mismo escuadrón."
        )
    if friendship.status == Friendship.Status.PENDING:
        if friendship.requester_id == requester.id:
            raise ArenaServiceError(
                409, "solicitud_pendiente", "Ya enviaste una solicitud a este guerrero."
            )
        friendship.status = Friendship.Status.ACCEPTED
        friendship.save(update_fields=["status", "updated_at"])
        _notify_friend_accepted(friendship, friendship.requester, friendship.addressee)
        _notify_friend_accepted(friendship, friendship.addressee, friendship.requester)
        return friendship, "accepted"

    friendship.requester = requester
    friendship.addressee = addressee
    friendship.status = Friendship.Status.PENDING
    friendship.save(update_fields=["requester", "addressee", "pair_key", "status", "updated_at"])
    _create_friend_request_notification(friendship)
    return friendship, "requested"


def _create_friend_request_notification(friendship):
    requester_name = get_warrior_profile(friendship.requester).display_name
    return _create_notification(
        recipient=friendship.addressee,
        actor=friendship.requester,
        kind=InAppNotification.Kind.FRIEND_REQUEST,
        title="Nueva solicitud de amistad",
        body=f"{requester_name} quiere unirse a tu escuadrón.",
        payload={"friendship_id": friendship.id},
    )


@transaction.atomic
def request_friendship(user, raw_friend_code):
    friend_code = raw_friend_code.strip().upper()
    if not friend_code:
        raise ArenaServiceError(400, "codigo_invalido", "Ingresa un código de amigo.")

    requester_profile = get_warrior_profile(user)
    target_profile = (
        WarriorProfile.objects.select_related("user")
        .filter(friend_code__iexact=friend_code, user__is_active=True)
        .first()
    )
    if target_profile is None:
        raise ArenaServiceError(
            404, "codigo_no_encontrado", "No encontramos ese código de amigo."
        )
    if target_profile.user_id == user.id:
        raise ArenaServiceError(
            400, "codigo_propio", "Ese es tu propio código de amigo."
        )

    pair_key = ":".join(
        str(value) for value in sorted((user.id, target_profile.user_id))
    )
    existing = Friendship.objects.select_for_update().filter(pair_key=pair_key).first()
    if existing is not None:
        return _existing_request_response(
            existing, user, target_profile.user
        )

    try:
        with transaction.atomic():
            friendship = Friendship.objects.create(
                requester=user,
                addressee=target_profile.user,
                status=Friendship.Status.PENDING,
            )
    except IntegrityError:
        existing = Friendship.objects.select_for_update().filter(pair_key=pair_key).first()
        if existing is None:
            raise
        return _existing_request_response(
            existing, user, target_profile.user
        )
    _create_friend_request_notification(friendship)
    return friendship, "requested"


@transaction.atomic
def accept_friendship(user, friendship_id):
    friendship = (
        Friendship.objects.select_for_update()
        .filter(pk=friendship_id, addressee=user)
        .first()
    )
    if friendship is None:
        raise ArenaServiceError(404, "solicitud_no_encontrada", "No encontramos esa solicitud.")
    if friendship.status != Friendship.Status.PENDING:
        raise ArenaServiceError(
            409, "solicitud_no_pendiente", "La solicitud ya no está pendiente."
        )
    friendship.status = Friendship.Status.ACCEPTED
    friendship.save(update_fields=["status", "updated_at"])
    _notify_friend_accepted(friendship, friendship.requester, user)
    return friendship


@transaction.atomic
def decline_friendship(user, friendship_id):
    friendship = (
        Friendship.objects.select_for_update()
        .filter(
            Q(requester=user) | Q(addressee=user),
            pk=friendship_id,
            status=Friendship.Status.PENDING,
        )
        .first()
    )
    if friendship is None:
        raise ArenaServiceError(
            404, "solicitud_no_encontrada", "No encontramos una solicitud pendiente."
        )
    friendship.status = Friendship.Status.DECLINED
    friendship.save(update_fields=["status", "updated_at"])
    return friendship


@transaction.atomic
def remove_friendship(user, friendship_id):
    friendship = (
        Friendship.objects.select_for_update()
        .filter(
            Q(requester=user) | Q(addressee=user),
            pk=friendship_id,
            status=Friendship.Status.ACCEPTED,
        )
        .first()
    )
    if friendship is None:
        raise ArenaServiceError(404, "amistad_no_encontrada", "No encontramos esa amistad.")
    friendship.delete()


def _medal_payload(medal):
    details = MEDAL_CATALOG.get(medal.code, {})
    return {
        "code": medal.code,
        "title": details.get("title", medal.code.replace("_", " ").title()),
        "description": details.get("description", ""),
        "tier": medal.tier,
        "icon": details.get("icon", "medal"),
        "requirement": details.get("requirement", ""),
        "earned_at": medal.earned_at.isoformat(),
    }


def _medal_sort_key(medal):
    tier_order = {
        WarriorMedal.Tier.MYTHIC: 4,
        WarriorMedal.Tier.GOLD: 3,
        WarriorMedal.Tier.SILVER: 2,
        WarriorMedal.Tier.BRONZE: 1,
    }
    return tier_order.get(medal.tier, 0), medal.earned_at


def boss_catalog_payload(warrior):
    victories = warrior.boss_victories_count
    gods_unlocked = victories >= GOD_UNLOCK_THRESHOLD
    return [
        {
            **details,
            "hp_multiplier": float(details["hp_multiplier"]),
            "is_unlocked": (
                details["tier"] == BattleArena.BossTier.BEAST or gods_unlocked
            ),
        }
        for details in BOSS_CATALOG.values()
    ]


def difficulty_target_payload(metric, difficulty, duration_days):
    daily_target = DIFFICULTY_REFERENCE_TARGETS[difficulty][metric]
    units = {
        BattleArena.Metric.ACTIVE_KCAL: "kcal",
        BattleArena.Metric.WORKOUT_MINUTES: "min",
        BattleArena.Metric.CALORIE_PRECISION: "pts",
        BattleArena.Metric.CONSISTENCY_DAYS: "pts",
    }
    return {
        "daily": daily_target,
        "total": daily_target * duration_days,
        "unit": units[metric],
    }


def _meets_difficulty_effort_target(participant):
    arena = participant.arena
    target = difficulty_target_payload(
        arena.metric,
        arena.difficulty,
        arena.duration_days,
    )
    return participant.score >= target["total"]


def featured_medals(user, limit=3):
    medals = list(WarriorMedal.objects.filter(user=user))
    medals.sort(key=_medal_sort_key, reverse=True)
    return [_medal_payload(medal) for medal in medals[:limit]]


def _squad_team_statistics(arena, participants):
    teams = {
        "A": [participant for participant in participants if participant.team == "A"],
        "B": [participant for participant in participants if participant.team == "B"],
    }
    statistics = {}
    for code, members in teams.items():
        joined = [
            participant
            for participant in members
            if participant.status == ArenaParticipant.Status.JOINED
        ]
        invited_count = sum(
            participant.status == ArenaParticipant.Status.INVITED
            for participant in members
        )
        raw_total = sum(
            (Decimal(str(participant.score or 0)) for participant in joined),
            ZERO,
        )
        joined_count = len(joined)
        statistics[code] = {
            "code": code,
            "name": arena.team_a_name if code == "A" else arena.team_b_name,
            "avg_score": (
                round(float(raw_total / joined_count), 1)
                if joined_count
                else 0.0
            ),
            "raw_total": float(raw_total),
            "joined_count": joined_count,
            "invited_count": invited_count,
            "is_underdog": False,
            "is_winner": any(participant.is_winner for participant in joined),
        }
    statistics["A"]["is_underdog"] = (
        statistics["A"]["joined_count"] < statistics["B"]["joined_count"]
    )
    statistics["B"]["is_underdog"] = (
        statistics["B"]["joined_count"] < statistics["A"]["joined_count"]
    )
    statistics["is_asymmetric"] = (
        statistics["A"]["joined_count"] != statistics["B"]["joined_count"]
        or (
            statistics["A"]["joined_count"] + statistics["A"]["invited_count"]
            != statistics["B"]["joined_count"] + statistics["B"]["invited_count"]
        )
    )
    return statistics


def _squad_mvp_user_id(participants):
    candidates = [
        participant
        for participant in participants
        if participant.status == ArenaParticipant.Status.JOINED
        and participant.score > 0
    ]
    if not candidates:
        return None
    return min(
        candidates,
        key=lambda participant: (-participant.score, participant.id),
    ).user_id


def _squad_winner_team(statistics):
    team_a = statistics["A"]
    team_b = statistics["B"]
    if not team_a["joined_count"] or not team_b["joined_count"]:
        return None
    if team_a["avg_score"] > team_b["avg_score"]:
        return "A"
    if team_b["avg_score"] > team_a["avg_score"]:
        return "B"
    return None


def evaluate_and_grant_medals(user, arena=None):
    warrior = get_warrior_profile(user)
    participations = list(
        ArenaParticipant.objects.filter(
            user=user,
            status=ArenaParticipant.Status.JOINED,
            arena__status=BattleArena.Status.COMPLETED,
        )
        .select_related("arena")
        .order_by("arena__created_at", "arena_id")
    )
    earned = {}
    boss_wins = []
    if participations:
        earned["FIRST_BLOOD"] = participations[0].arena

    for participation in participations:
        completed_arena = participation.arena
        if participation.is_winner:
            if completed_arena.mode == BattleArena.Mode.DUEL_1V1:
                earned.setdefault("DUELIST_VICTOR", completed_arena)
            elif completed_arena.mode == BattleArena.Mode.COLISEUM_GROUP:
                earned.setdefault("COLISEUM_CHAMPION", completed_arena)
            elif completed_arena.mode == BattleArena.Mode.COOP_BOSS:
                earned.setdefault("BEAST_SLAYER", completed_arena)
                boss_wins.append(participation)
                if completed_arena.boss_tier == BattleArena.BossTier.GOD:
                    earned.setdefault("GOD_SLAYER", completed_arena)

        if completed_arena.mode == BattleArena.Mode.SQUAD_WAR:
            squad_participants = list(
                ArenaParticipant.objects.filter(arena=completed_arena)
            )
            squad_statistics = _squad_team_statistics(
                completed_arena,
                squad_participants,
            )
            team_statistics = squad_statistics.get(participation.team)
            if (
                participation.is_winner
                and team_statistics
                and team_statistics["is_underdog"]
            ):
                earned.setdefault("UNDERDOG_VICTOR", completed_arena)
            if (
                squad_statistics["A"]["joined_count"] > 0
                and squad_statistics["B"]["joined_count"] > 0
                and _squad_mvp_user_id(squad_participants) == user.id
            ):
                earned.setdefault("SQUAD_MVP", completed_arena)

        if (
            completed_arena.metric == BattleArena.Metric.ACTIVE_KCAL
            and participation.score > 2500
        ) or (
            completed_arena.metric == BattleArena.Metric.WORKOUT_MINUTES
            and participation.score > 300
        ):
            earned.setdefault("TITAN_OUTPUT", completed_arena)
        if (
            completed_arena.metric == BattleArena.Metric.CALORIE_PRECISION
            and participation.score >= 500
        ):
            earned.setdefault("IRON_PRECISION", completed_arena)
        if (
            completed_arena.metric == BattleArena.Metric.CONSISTENCY_DAYS
            and completed_arena.duration_days >= 7
            and participation.score >= completed_arena.duration_days * 100
        ):
            earned.setdefault("RELENTLESS_CONSISTENCY", completed_arena)
        if completed_arena.difficulty == BattleArena.Difficulty.TITAN and (
            (
                completed_arena.mode == BattleArena.Mode.COOP_BOSS
                and participation.is_winner
            )
            or _meets_difficulty_effort_target(participation)
        ):
            earned.setdefault("TITAN_CHALLENGER", completed_arena)

    if warrior.wins_count >= 3:
        earned.setdefault(
            "TRIPLE_CROWN",
            arena if arena is not None and arena.status == BattleArena.Status.COMPLETED else None,
        )
    if len(boss_wins) >= GOD_UNLOCK_THRESHOLD:
        earned.setdefault(
            "PANTHEON_CONQUEROR",
            boss_wins[GOD_UNLOCK_THRESHOLD - 1].arena,
        )

    created = []
    for code, qualifying_arena in earned.items():
        medal, was_created = WarriorMedal.objects.get_or_create(
            user=user,
            code=code,
            defaults={
                "tier": MEDAL_CATALOG[code]["tier"],
                "arena": qualifying_arena,
            },
        )
        if was_created:
            created.append(medal)
    return created


def warrior_payload(warrior, *, include_streak=False, include_medals=False):
    payload = {
        "id": warrior.id,
        "friend_code": warrior.friend_code,
        "display_name": warrior.display_name,
        "civilization": warrior.civilization,
        "archetype": warrior.archetype,
        "battle_motto": warrior.battle_motto,
        "xp": warrior.xp,
        "level": warrior.level,
        "rank_title": warrior.rank_title,
        "xp_in_level": warrior.xp_in_level,
        "xp_for_next_level": 1000,
        "wins_count": warrior.wins_count,
        "featured_medals": featured_medals(warrior.user),
    }
    if include_medals:
        medals = list(WarriorMedal.objects.filter(user=warrior.user))
        medals.sort(key=_medal_sort_key, reverse=True)
        payload["medals"] = [_medal_payload(medal) for medal in medals]
        payload["medals_summary"] = {
            "unlocked": len(medals),
            "total": len(MEDAL_CATALOG),
        }
        payload["medal_catalog"] = [
            {"code": code, **details} for code, details in MEDAL_CATALOG.items()
        ]
        payload["civilization_options"] = list(CIVILIZATION_CATALOG)
        victories = warrior.boss_victories_count
        payload.update(
            {
                "boss_victories_count": victories,
                "gods_unlocked": victories >= GOD_UNLOCK_THRESHOLD,
                "gods_unlock_remaining": max(0, GOD_UNLOCK_THRESHOLD - victories),
                "boss_catalog": boss_catalog_payload(warrior),
            }
        )
    if include_streak:
        payload["active_streak_days"] = daily_summary(
            warrior.user, timezone.localdate()
        )["active_streak_days"]
    return payload


def friendship_payload(friendship, user, *, include_streak=False):
    other_user = (
        friendship.addressee
        if friendship.requester_id == user.id
        else friendship.requester
    )
    warrior = get_warrior_profile(other_user)
    return {
        "id": friendship.id,
        "user_id": other_user.id,
        "status": friendship.status,
        "created_at": friendship.created_at.isoformat(),
        "updated_at": friendship.updated_at.isoformat(),
        "warrior_profile": warrior_payload(warrior, include_streak=include_streak),
    }


def notification_payload(notification):
    actor_name = None
    if notification.actor_id is not None:
        actor = WarriorProfile.objects.filter(user_id=notification.actor_id).first()
        actor_name = actor.display_name if actor else _display_name_for(notification.actor)
    return {
        "id": notification.id,
        "kind": notification.kind,
        "title": notification.title,
        "body": notification.body,
        "payload": notification.payload,
        "is_read": notification.is_read,
        "created_at": notification.created_at.isoformat(),
        "actor_display_name": actor_name,
    }


DURATION_CHOICES = {3, 7, 14, 30}
NUDGE_COOLDOWN = timedelta(minutes=15)
HEALTHY_CALORIE_FLOOR = Decimal("1200")
ZERO = Decimal("0")


def _battle_error(status, code, message):
    raise ArenaServiceError(status, code, message)


def suggested_boss_target_points(
    metric,
    duration_days,
    participant_count,
    difficulty=BattleArena.Difficulty.WARRIOR,
    boss_archetype=None,
):
    """Scale team goals by party, duration, challenge, and boss health."""
    difficulty_multiplier = DIFFICULTY_MULTIPLIERS[difficulty]
    boss_multiplier = (
        BOSS_CATALOG[boss_archetype]["hp_multiplier"]
        if boss_archetype in BOSS_CATALOG
        else Decimal("1.0")
    )
    team_days = participant_count * duration_days
    if metric == BattleArena.Metric.ACTIVE_KCAL:
        daily = min(Decimal("900"), Decimal("450") * difficulty_multiplier * boss_multiplier)
        return ceil(daily * team_days)
    if metric == BattleArena.Metric.WORKOUT_MINUTES:
        daily = min(Decimal("120"), Decimal("45") * difficulty_multiplier * boss_multiplier)
        return ceil(daily * team_days)

    daily_base = Decimal(
        DIFFICULTY_REFERENCE_TARGETS[difficulty][metric]
    )
    theoretical_cap = 100 * team_days
    return min(
        theoretical_cap,
        ceil(daily_base * boss_multiplier * team_days),
    )


def _accepted_friends_for_invites(creator, friendship_ids):
    if not friendship_ids or len(set(friendship_ids)) != len(friendship_ids):
        _battle_error(
            400,
            "invitaciones_invalidas",
            "Selecciona amigos distintos para invitar.",
        )
    friendships = list(
        Friendship.objects.filter(
            id__in=friendship_ids,
            status=Friendship.Status.ACCEPTED,
        )
        .filter(Q(requester=creator) | Q(addressee=creator))
        .select_for_update()
    )
    if len(friendships) != len(friendship_ids):
        _battle_error(
            400,
            "amigo_no_aceptado",
            "Solo puedes invitar a amigos que ya aceptaron tu solicitud.",
        )
    friends = []
    for friendship in friendships:
        friend = (
            friendship.addressee
            if friendship.requester_id == creator.id
            else friendship.requester
        )
        if not friend.is_active:
            _battle_error(
                400,
                "amigo_no_disponible",
                "Uno de los amigos seleccionados no está disponible.",
            )
        friends.append(friend)
    if len({friend.id for friend in friends}) != len(friends):
        _battle_error(
            400,
            "invitaciones_duplicadas",
            "No puedes invitar dos veces al mismo amigo.",
        )
    return friends


def _accepted_friends_for_user_ids(creator, friend_ids):
    if len(set(friend_ids)) != len(friend_ids):
        _battle_error(
            400,
            "invitaciones_duplicadas",
            "No puedes asignar a un amigo más de una vez.",
        )
    if creator.id in friend_ids:
        _battle_error(
            400,
            "creador_como_invitado",
            "El creador ya forma parte del Escuadrón A.",
        )
    friendships = list(
        Friendship.objects.filter(status=Friendship.Status.ACCEPTED)
        .filter(
            Q(requester=creator, addressee_id__in=friend_ids)
            | Q(addressee=creator, requester_id__in=friend_ids)
        )
        .select_related("requester", "addressee")
        .select_for_update()
    )
    friends_by_id = {
        (
            friendship.addressee_id
            if friendship.requester_id == creator.id
            else friendship.requester_id
        ): (
            friendship.addressee
            if friendship.requester_id == creator.id
            else friendship.requester
        )
        for friendship in friendships
    }
    if len(friends_by_id) != len(friend_ids):
        _battle_error(
            400,
            "amigo_no_aceptado",
            "Todos los integrantes deben ser amigos que ya aceptaron la solicitud.",
        )
    friends = [friends_by_id[friend_id] for friend_id in friend_ids]
    if any(not friend.is_active for friend in friends):
        _battle_error(
            400,
            "amigo_no_disponible",
            "Uno de los amigos seleccionados no está disponible.",
        )
    return friends


@transaction.atomic
def create_battle_arena(creator, data):
    mode = data.get("mode")
    metric = data.get("metric")
    duration_days = data.get("duration_days")
    difficulty = data.get("difficulty") or BattleArena.Difficulty.WARRIOR
    title = (data.get("title") or "").strip()
    friendship_ids = data.get("friendship_ids") or []
    team_a_friend_ids = data.get("team_a_friend_ids") or []
    team_b_friend_ids = data.get("team_b_friend_ids") or []
    team_a_name = "Legión Carmesí"
    team_b_name = "Guardia Obsidiana"
    team_a_friends = []
    team_b_friends = []

    if mode not in BattleArena.Mode.values:
        _battle_error(400, "modo_invalido", "El modo de Arena no es válido.")
    if metric not in BattleArena.Metric.values:
        _battle_error(400, "metrica_invalida", "La métrica seleccionada no es válida.")
    if duration_days not in DURATION_CHOICES:
        _battle_error(400, "duracion_invalida", "La duración debe ser 3, 7, 14 o 30 días.")
    if difficulty not in BattleArena.Difficulty.values:
        _battle_error(
            400,
            "dificultad_invalida",
            "La dificultad elegida no está disponible.",
        )
    if not title:
        _battle_error(400, "titulo_invalido", "Escribe un nombre para la Arena.")
    if len(title) > 100:
        _battle_error(400, "titulo_invalido", "El nombre admite hasta 100 caracteres.")
    if mode == BattleArena.Mode.SQUAD_WAR:
        if friendship_ids:
            _battle_error(
                400,
                "invitaciones_invalidas",
                "Usa team_a_friend_ids y team_b_friend_ids para asignar los bandos.",
            )
        all_friend_ids = [*team_a_friend_ids, *team_b_friend_ids]
        if not team_b_friend_ids:
            _battle_error(
                400,
                "escuadron_b_vacio",
                "Asigna al menos un amigo al Escuadrón B.",
            )
        if len(all_friend_ids) != len(set(all_friend_ids)):
            _battle_error(
                400,
                "invitaciones_duplicadas",
                "No puedes repetir a un amigo ni asignarlo a ambos escuadrones.",
            )
        total_participants = len(all_friend_ids) + 1
        if not 3 <= total_participants <= 12:
            _battle_error(
                400,
                "cantidad_participantes_invalida",
                "Una Guerra de Escuadrones necesita entre 3 y 12 participantes.",
            )
        team_a_name = (data.get("team_a_name") or "").strip() or team_a_name
        team_b_name = (data.get("team_b_name") or "").strip() or team_b_name
        if len(team_a_name) > 50 or len(team_b_name) > 50:
            _battle_error(
                400,
                "nombre_equipo_invalido",
                "Cada nombre de escuadrón admite hasta 50 caracteres.",
            )
        team_a_friends = _accepted_friends_for_user_ids(
            creator,
            team_a_friend_ids,
        )
        team_b_friends = _accepted_friends_for_user_ids(
            creator,
            team_b_friend_ids,
        )
        friends = [*team_a_friends, *team_b_friends]
    else:
        if mode == BattleArena.Mode.DUEL_1V1 and len(friendship_ids) != 1:
            _battle_error(
                400,
                "invitaciones_invalidas",
                "Un duelo necesita exactamente un amigo.",
            )
        if mode in {
            BattleArena.Mode.COLISEUM_GROUP,
            BattleArena.Mode.COOP_BOSS,
        } and not 1 <= len(friendship_ids) <= 9:
            _battle_error(
                400,
                "invitaciones_invalidas",
                "Invita entre 1 y 9 amigos para esta Arena.",
            )
        friends = _accepted_friends_for_invites(creator, friendship_ids)
    boss_archetype = data.get("boss_archetype")
    boss_target_points = 0
    boss_details = None
    if mode == BattleArena.Mode.COOP_BOSS:
        boss_details = BOSS_CATALOG.get(boss_archetype)
        if boss_archetype not in BattleArena.BossArchetype.values or boss_details is None:
            _battle_error(400, "jefe_invalido", "Selecciona un jefe mitológico.")
        if boss_details["tier"] == BattleArena.BossTier.GOD:
            boss_victories = get_warrior_profile(creator).boss_victories_count
            gods_unlock_remaining = max(0, GOD_UNLOCK_THRESHOLD - boss_victories)
            if gods_unlock_remaining:
                noun = "jefe" if gods_unlock_remaining == 1 else "jefes"
                _battle_error(
                    403,
                    "dioses_bloqueados",
                    (
                        f"Derrota {gods_unlock_remaining} {noun} cooperativo"
                        f"{'' if gods_unlock_remaining == 1 else 's'} más para desbloquear "
                        "los Jefes Nivel Dios."
                    ),
                )
        boss_target_points = data.get("boss_target_points") or suggested_boss_target_points(
            metric,
            duration_days,
            len(friends) + 1,
            difficulty,
            boss_archetype,
        )
        if boss_target_points < 1:
            _battle_error(400, "meta_invalida", "La meta del jefe debe ser mayor que cero.")
    elif boss_archetype or data.get("boss_target_points"):
        _battle_error(
            400,
            "jefe_no_aplicable",
            "El jefe y su meta solo se configuran en modo cooperativo.",
        )

    starts_immediately = mode != BattleArena.Mode.DUEL_1V1
    now = timezone.now()
    today = timezone.localdate(now)
    arena = BattleArena.objects.create(
        title=title,
        creator=creator,
        mode=mode,
        metric=metric,
        status=(
            BattleArena.Status.ACTIVE
            if starts_immediately
            else BattleArena.Status.PENDING
        ),
        duration_days=duration_days,
        starts_at=today if starts_immediately else None,
        ends_at=(
            today + timedelta(days=duration_days - 1)
            if starts_immediately
            else None
        ),
        boss_archetype=boss_archetype if mode == BattleArena.Mode.COOP_BOSS else None,
        difficulty=difficulty,
        boss_tier=(
            boss_details["tier"]
            if boss_details is not None
            else BattleArena.BossTier.BEAST
        ),
        boss_target_points=boss_target_points,
        team_a_name=team_a_name,
        team_b_name=team_b_name,
    )
    ArenaParticipant.objects.create(
        arena=arena,
        user=creator,
        status=ArenaParticipant.Status.JOINED,
        joined_at=now,
        team=(
            ArenaParticipant.Team.A
            if mode == BattleArena.Mode.SQUAD_WAR
            else ArenaParticipant.Team.NONE
        ),
    )
    creator_name = get_warrior_profile(creator).display_name
    ArenaEvent.objects.create(
        arena=arena,
        actor=creator,
        kind=ArenaEvent.Kind.ARENA_CREATED,
        message=f"{creator_name} creó «{title}».",
        metadata={"mode": mode, "metric": metric},
    )
    if starts_immediately:
        ArenaEvent.objects.create(
            arena=arena,
            actor=creator,
            kind=ArenaEvent.Kind.ARENA_STARTED,
            message=f"«{title}» está en vivo.",
            metadata={"starts_at": today.isoformat()},
        )

    for friend in friends:
        invitee_team = (
            "A"
            if friend.id in {teammate.id for teammate in team_a_friends}
            else "B"
            if mode == BattleArena.Mode.SQUAD_WAR
            else ""
        )
        ArenaParticipant.objects.create(
            arena=arena,
            user=friend,
            status=ArenaParticipant.Status.INVITED,
            team=invitee_team,
        )
        team_name = team_a_name if invitee_team == "A" else team_b_name
        invitation_body = (
            f"{creator_name} te convocó a {team_name} en «{title}»."
            if mode == BattleArena.Mode.SQUAD_WAR
            else f"{creator_name} te invitó a «{title}»."
        )
        _create_notification(
            recipient=friend,
            actor=creator,
            kind=InAppNotification.Kind.CHALLENGE_INVITE,
            title="Nueva invitación a una Arena",
            body=invitation_body,
            payload={
                "arena_id": arena.id,
                **({"team": invitee_team} if invitee_team else {}),
            },
        )
    return arena


@transaction.atomic
def accept_battle_invitation(user, arena_id):
    arena = BattleArena.objects.select_for_update().filter(pk=arena_id).first()
    participant = (
        ArenaParticipant.objects.select_for_update()
        .filter(arena_id=arena_id, user=user)
        .first()
    )
    if arena is None or participant is None:
        _battle_error(404, "arena_no_encontrada", "No encontramos esa invitación.")
    if participant.status != ArenaParticipant.Status.INVITED:
        _battle_error(409, "invitacion_no_pendiente", "La invitación ya fue respondida.")
    if arena.status not in {BattleArena.Status.PENDING, BattleArena.Status.ACTIVE}:
        _battle_error(409, "arena_no_disponible", "Esta Arena ya no acepta participantes.")

    now = timezone.now()
    if (
        arena.status == BattleArena.Status.ACTIVE
        and arena.ends_at is not None
        and timezone.localdate(now) > arena.ends_at
    ):
        _battle_error(409, "arena_finalizada", "Esta Arena ya terminó y no acepta participantes.")
    participant.status = ArenaParticipant.Status.JOINED
    participant.joined_at = now
    participant.save(update_fields=["status", "joined_at"])

    if arena.mode == BattleArena.Mode.DUEL_1V1:
        if arena.status != BattleArena.Status.PENDING:
            _battle_error(409, "arena_no_disponible", "Este duelo ya no está pendiente.")
        today = timezone.localdate(now)
        creator_participant = (
            ArenaParticipant.objects.select_for_update()
            .filter(arena=arena, user=arena.creator)
            .first()
        )
        if creator_participant is None:
            raise RuntimeError("El creador de la Arena no tiene participación.")
        creator_participant.joined_at = now
        creator_participant.save(update_fields=["joined_at"])
        arena.status = BattleArena.Status.ACTIVE
        arena.starts_at = today
        arena.ends_at = today + timedelta(days=arena.duration_days - 1)
        arena.save(update_fields=["status", "starts_at", "ends_at", "updated_at"])
        actor_name = get_warrior_profile(user).display_name
        ArenaEvent.objects.create(
            arena=arena,
            actor=user,
            kind=ArenaEvent.Kind.ARENA_STARTED,
            message=f"{actor_name} aceptó el duelo. «{arena.title}» está en vivo.",
            metadata={"starts_at": today.isoformat()},
        )
        for joined in ArenaParticipant.objects.filter(
            arena=arena,
            status=ArenaParticipant.Status.JOINED,
        ).select_related("user"):
            _create_notification(
                recipient=joined.user,
                actor=user,
                kind=InAppNotification.Kind.ARENA_STARTED,
                title="¡La Arena está en vivo!",
                body=f"El duelo «{arena.title}» ya comenzó.",
                payload={"arena_id": arena.id},
            )
    else:
        actor_name = get_warrior_profile(user).display_name
        ArenaEvent.objects.create(
            arena=arena,
            actor=user,
            kind=ArenaEvent.Kind.PLAYER_JOINED,
            message=f"{actor_name} se unió a la Arena.",
            metadata={"participant_id": participant.id},
        )
    return arena


@transaction.atomic
def decline_battle_invitation(user, arena_id):
    participant = (
        ArenaParticipant.objects.select_for_update()
        .filter(
            arena_id=arena_id,
            user=user,
            status=ArenaParticipant.Status.INVITED,
            arena__status__in=[BattleArena.Status.PENDING, BattleArena.Status.ACTIVE],
        )
        .first()
    )
    if participant is None:
        _battle_error(404, "invitacion_no_encontrada", "No encontramos esa invitación pendiente.")
    participant.status = ArenaParticipant.Status.DECLINED
    participant.save(update_fields=["status"])
    return participant.arena


@transaction.atomic
def cancel_battle_arena(user, arena_id):
    arena = BattleArena.objects.select_for_update().filter(pk=arena_id).first()
    if arena is None:
        _battle_error(404, "arena_no_encontrada", "No encontramos esa Arena.")
    if arena.creator_id != user.id:
        _battle_error(404, "arena_no_encontrada", "No encontramos esa Arena.")
    if arena.status == BattleArena.Status.PENDING:
        pass
    elif arena.status == BattleArena.Status.ACTIVE:
        another_joined = ArenaParticipant.objects.filter(
            arena=arena,
            status=ArenaParticipant.Status.JOINED,
        ).exclude(user=user).exists()
        if another_joined:
            _battle_error(
                409,
                "arena_ya_iniciada",
                "No puedes cancelar después de que otro guerrero se haya unido.",
            )
    else:
        _battle_error(409, "arena_no_cancelable", "Esta Arena ya no se puede cancelar.")
    arena.status = BattleArena.Status.CANCELLED
    arena.save(update_fields=["status", "updated_at"])
    return arena


@transaction.atomic
def send_arena_nudge(
    user,
    arena_id,
    message,
    target_participant_id=None,
    target_scope="ALL",
    target_user_id=None,
):
    arena = BattleArena.objects.select_for_update().filter(pk=arena_id).first()
    if arena is None or arena.status != BattleArena.Status.ACTIVE:
        _battle_error(404, "arena_no_encontrada", "No encontramos una Arena activa.")
    if arena.ends_at is not None and timezone.localdate() > arena.ends_at:
        _battle_error(409, "arena_finalizada", "Esta Arena ya terminó.")
    sender = (
        ArenaParticipant.objects.select_for_update()
        .filter(
            arena=arena,
            user=user,
            status=ArenaParticipant.Status.JOINED,
        )
        .first()
    )
    if sender is None:
        _battle_error(404, "arena_no_encontrada", "No encontramos una Arena activa.")
    if target_scope not in {"ALL", "ALLY_TEAM", "ENEMY_TEAM"}:
        _battle_error(400, "destino_invalido", "El destino del ánimo no es válido.")
    if (
        target_scope != "ALL"
        and arena.mode != BattleArena.Mode.SQUAD_WAR
    ):
        _battle_error(
            400,
            "destino_no_aplicable",
            "Los destinos por escuadrón solo aplican a Guerras de Escuadrones.",
        )
    if (
        arena.mode == BattleArena.Mode.SQUAD_WAR
        and sender.team not in {
            ArenaParticipant.Team.A,
            ArenaParticipant.Team.B,
        }
    ):
        _battle_error(409, "escuadron_invalido", "No encontramos tu escuadrón.")
    message = (message or "").strip()
    if not message or len(message) > 120:
        _battle_error(
            400,
            "mensaje_invalido",
            "El mensaje debe tener entre 1 y 120 caracteres.",
        )
    now = timezone.now()
    if sender.last_nudged_at is not None:
        seconds_left = NUDGE_COOLDOWN.total_seconds() - (
            now - sender.last_nudged_at
        ).total_seconds()
        if seconds_left > 0:
            minutes_left = max(1, ceil(seconds_left / 60))
            _battle_error(
                429,
                "nudge_enfriamiento",
                f"Podrás enviar otro ánimo en {minutes_left} min.",
            )

    recipients = ArenaParticipant.objects.filter(
        arena=arena,
        status=ArenaParticipant.Status.JOINED,
    ).exclude(user=user)
    if target_scope == "ALLY_TEAM":
        recipients = recipients.filter(team=sender.team)
    elif target_scope == "ENEMY_TEAM":
        recipients = recipients.filter(
            team__in=[ArenaParticipant.Team.A, ArenaParticipant.Team.B]
        ).exclude(team=sender.team)
    if target_participant_id is not None:
        recipient = recipients.filter(pk=target_participant_id).first()
        if recipient is None:
            _battle_error(
                400,
                "destinatario_invalido",
                "El destinatario debe ser otro participante unido a esta Arena.",
            )
        recipients = recipients.filter(pk=recipient.pk)
    if target_user_id is not None:
        recipient = recipients.filter(user_id=target_user_id).first()
        if recipient is None:
            _battle_error(
                400,
                "destinatario_invalido",
                "El destinatario debe ser otro participante unido a esta Arena.",
            )
        recipients = recipients.filter(user_id=recipient.user_id)
    recipients = list(recipients.select_related("user"))
    if not recipients:
        _battle_error(409, "sin_destinatarios", "Aún no hay otro guerrero unido a esta Arena.")

    sender.last_nudged_at = now
    sender.save(update_fields=["last_nudged_at"])
    sender_name = get_warrior_profile(user).display_name
    event = ArenaEvent.objects.create(
        arena=arena,
        actor=user,
        kind=ArenaEvent.Kind.NUDGE,
        message=f"{sender_name}: {message}",
        metadata={
            "target_participant_id": target_participant_id,
            "recipient_participant_ids": [recipient.id for recipient in recipients],
            **(
                {
                    "target_scope": target_scope,
                    "target_user_id": target_user_id,
                }
                if arena.mode == BattleArena.Mode.SQUAD_WAR
                else {}
            ),
        },
    )
    for recipient in recipients:
        _create_notification(
            recipient=recipient.user,
            actor=user,
            kind=InAppNotification.Kind.ARENA_NUDGE,
            title=f"Ánimo en «{arena.title}»",
            body=f"{sender_name}: {message}",
            payload={
                "arena_id": arena.id,
                **(
                    {"target_scope": target_scope}
                    if arena.mode == BattleArena.Mode.SQUAD_WAR
                    else {}
                ),
            },
        )
    evaluate_and_grant_medals(user, arena=arena)
    return event


def _participant_score(arena, participant, end_date):
    start_date = arena.starts_at
    if participant.joined_at is not None:
        start_date = max(start_date, timezone.localdate(participant.joined_at))
    if start_date > end_date:
        return ZERO, 0
    date_range = (start_date, end_date)
    workouts = ExerciseSession.objects.filter(
        owner_id=participant.user_id,
        date__range=date_range,
    )
    meals = MealItem.objects.filter(
        meal__owner_id=participant.user_id,
        meal__date__range=date_range,
    )
    if participant.joined_at is not None:
        workouts = workouts.filter(created_at__gte=participant.joined_at)
        meals = meals.filter(
            Q(meal__eaten_at__gte=participant.joined_at)
            | (
                Q(meal__eaten_at__isnull=True)
                & Q(meal__created_at__gte=participant.joined_at)
            )
        )
    workout_count = workouts.count()
    meal_count = meals.values("meal_id").distinct().count()
    sessions_count = workout_count + meal_count

    if arena.metric == BattleArena.Metric.ACTIVE_KCAL:
        score = workouts.filter(estimated_kcal__isnull=False).aggregate(
            total=Sum("estimated_kcal")
        )["total"] or ZERO
    elif arena.metric == BattleArena.Metric.WORKOUT_MINUTES:
        score = workouts.filter(duration_minutes__isnull=False).aggregate(
            total=Sum("duration_minutes")
        )["total"] or ZERO
    elif arena.metric == BattleArena.Metric.CALORIE_PRECISION:
        profile = Profile.objects.filter(user_id=participant.user_id).only(
            "daily_calorie_goal_kcal"
        ).first()
        goal = profile.daily_calorie_goal_kcal if profile else None
        score = ZERO
        if goal is not None and goal > 0:
            daily_totals = meals.values("meal__date").annotate(total=Sum("kcal_total"))
            for entry in daily_totals:
                consumed = entry["total"] or ZERO
                if consumed < HEALTHY_CALORIE_FLOOR:
                    continue
                variance = abs(consumed - goal) / goal
                if variance <= Decimal("0.10"):
                    score += Decimal("100")
                elif variance <= Decimal("0.15"):
                    score += Decimal("50")
    else:
        meal_days = set(meals.values_list("meal__date", flat=True).distinct())
        workout_days = set(workouts.values_list("date", flat=True).distinct())
        score = Decimal(100 * len(meal_days | workout_days))
    return Decimal(str(score)), sessions_count


def _score_description(metric, delta):
    if metric == BattleArena.Metric.ACTIVE_KCAL:
        unit = "kcal"
    elif metric == BattleArena.Metric.WORKOUT_MINUTES:
        unit = "min"
    else:
        unit = "pts"
    return f"+{delta.normalize():g} {unit}"


def _create_progress_event(arena, participant, delta):
    description = _score_description(arena.metric, delta)
    name = get_warrior_profile(participant.user).display_name
    ArenaEvent.objects.create(
        arena=arena,
        actor=participant.user,
        kind=ArenaEvent.Kind.PROGRESS_UPDATE,
        message=f"{name} sumó {description}.",
        points_delta=int(round(delta)),
        metadata={
            "metric": arena.metric,
            "score_delta": float(delta),
            "score": participant.score,
        },
    )


def _sync_squad_overtake(arena, participants):
    statistics = _squad_team_statistics(arena, participants)
    team_a = statistics["A"]
    team_b = statistics["B"]
    leading_team = ""
    if team_a["avg_score"] > 0 and team_a["avg_score"] > team_b["avg_score"]:
        leading_team = "A"
    elif team_b["avg_score"] > 0 and team_b["avg_score"] > team_a["avg_score"]:
        leading_team = "B"
    previous_leader = arena.leading_team
    if leading_team != previous_leader:
        arena.leading_team = leading_team
        arena.save(update_fields=["leading_team", "updated_at"])
    if (
        not leading_team
        or previous_leader not in {"A", "B"}
        or leading_team == previous_leader
    ):
        return

    leader_name = (
        arena.team_a_name if leading_team == "A" else arena.team_b_name
    )
    displaced_name = (
        arena.team_a_name if previous_leader == "A" else arena.team_b_name
    )
    leader_members = [
        participant
        for participant in participants
        if participant.team == leading_team
    ]
    displaced_members = [
        participant
        for participant in participants
        if participant.team == previous_leader
    ]
    actor = min(
        leader_members,
        key=lambda participant: (-participant.score, participant.id),
    )
    metadata = {
        "previous_leading_team": previous_leader,
        "leading_team": leading_team,
        "team_a_avg_score": team_a["avg_score"],
        "team_b_avg_score": team_b["avg_score"],
    }
    ArenaEvent.objects.create(
        arena=arena,
        actor=actor.user,
        kind=ArenaEvent.Kind.OVERTAKE,
        message=f"{leader_name} tomó la delantera frente a {displaced_name}.",
        metadata=metadata,
    )
    for participant in displaced_members:
        _create_notification(
            recipient=participant.user,
            actor=actor.user,
            kind=InAppNotification.Kind.ARENA_OVERTAKE,
            title="Tomaron la delantera en la Arena",
            body=f"{leader_name} superó a {displaced_name} en «{arena.title}».",
            payload={
                "arena_id": arena.id,
                "leading_team": leading_team,
                "displaced_team": previous_leader,
            },
        )


def _sync_overtake(arena, previous_scores, participants):
    if arena.mode == BattleArena.Mode.SQUAD_WAR:
        _sync_squad_overtake(arena, participants)
        return
    if arena.mode == BattleArena.Mode.COOP_BOSS:
        return
    previous_leaders = sorted(
        (p for p in participants if previous_scores[p.id] > 0),
        key=lambda p: (-previous_scores[p.id], p.id),
    )
    current_leaders = sorted(
        (p for p in participants if p.score > 0),
        key=lambda p: (-p.score, p.id),
    )
    if not previous_leaders or not current_leaders:
        return
    displaced = previous_leaders[0]
    leader = current_leaders[0]
    if (
        leader.user_id == displaced.user_id
        or leader.score <= previous_scores[displaced.id]
    ):
        return
    metadata = {
        "leader_participant_id": leader.id,
        "displaced_participant_id": displaced.id,
        "leader_score": leader.score,
        "displaced_score": float(previous_scores[displaced.id]),
    }
    if ArenaEvent.objects.filter(
        arena=arena,
        kind=ArenaEvent.Kind.OVERTAKE,
        metadata=metadata,
    ).exists():
        return
    leader_name = get_warrior_profile(leader.user).display_name
    ArenaEvent.objects.create(
        arena=arena,
        actor=leader.user,
        kind=ArenaEvent.Kind.OVERTAKE,
        message=f"{leader_name} tomó el primer puesto.",
        points_delta=0,
        metadata=metadata,
    )
    _create_notification(
        recipient=displaced.user,
        actor=leader.user,
        kind=InAppNotification.Kind.ARENA_OVERTAKE,
        title="Te adelantaron en la Arena",
        body=f"{leader_name} tomó el primer puesto en «{arena.title}».",
        payload={"arena_id": arena.id},
    )


def _sync_boss_milestones(arena, participants):
    if arena.mode != BattleArena.Mode.COOP_BOSS or arena.boss_target_points <= 0:
        return
    damage = sum((Decimal(str(p.score)) for p in participants), ZERO)
    actor = next(
        (p.user for p in participants if p.score > 0),
        arena.creator,
    )
    boss_name = BOSS_CATALOG.get(arena.boss_archetype, {}).get(
        "name",
        arena.boss_archetype,
    )
    for milestone, threshold in (
        (50, Decimal(arena.boss_target_points) / 2),
        (100, Decimal(arena.boss_target_points)),
    ):
        if damage < threshold or ArenaEvent.objects.filter(
            arena=arena,
            kind=ArenaEvent.Kind.BOSS_MILESTONE,
            metadata__milestone=milestone,
        ).exists():
            continue
        ArenaEvent.objects.create(
            arena=arena,
            actor=actor,
            kind=ArenaEvent.Kind.BOSS_MILESTONE,
            message=(
                "¡El escuadrón debilitó al jefe al 50%!"
                if milestone == 50
                else (
                    f"¡El escuadrón derrotó a {boss_name}, un Dios del Panteón!"
                    if arena.boss_tier == BattleArena.BossTier.GOD
                    else f"¡El escuadrón derrotó a {boss_name}!"
                )
            ),
            metadata={
                "milestone": milestone,
                "damage_points": float(damage),
                "boss_target_points": arena.boss_target_points,
                "boss_tier": arena.boss_tier,
            },
        )


def _finish_battle_arena(arena, participants, boss_defeated=False):
    if arena.status != BattleArena.Status.ACTIVE:
        return
    arena.status = BattleArena.Status.COMPLETED
    if arena.rewards_granted:
        arena.save(update_fields=["status", "updated_at"])
        return

    joined = [p for p in participants if p.status == ArenaParticipant.Status.JOINED]
    winners = []
    squad_statistics = None
    squad_winner_team = None
    squad_mvp_id = None
    is_underdog_victory = False
    if arena.mode == BattleArena.Mode.COOP_BOSS:
        if boss_defeated:
            winners = joined
    elif arena.mode == BattleArena.Mode.SQUAD_WAR:
        squad_statistics = _squad_team_statistics(arena, joined)
        squad_winner_team = _squad_winner_team(squad_statistics)
        if squad_statistics["A"]["joined_count"] and squad_statistics["B"]["joined_count"]:
            squad_mvp_id = _squad_mvp_user_id(joined)
        if squad_winner_team:
            winners = [
                participant
                for participant in joined
                if participant.team == squad_winner_team
            ]
            is_underdog_victory = squad_statistics[squad_winner_team]["is_underdog"]
    elif joined:
        highest_score = max(p.score for p in joined)
        if highest_score > 0:
            winners = [p for p in joined if p.score == highest_score]
    winner_ids = {participant.id for participant in winners}

    for participant in joined:
        is_winner = participant.id in winner_ids
        if arena.mode == BattleArena.Mode.SQUAD_WAR:
            both_teams_joined = bool(
                squad_statistics["A"]["joined_count"]
                and squad_statistics["B"]["joined_count"]
            )
            if not both_teams_joined:
                xp_earned = 0
            elif is_winner:
                multiplier = DIFFICULTY_XP_MULTIPLIERS[arena.difficulty]
                if is_underdog_victory:
                    multiplier *= Decimal("1.25")
                xp_earned = int(Decimal(160) * multiplier)
            else:
                xp_earned = 70
        elif arena.mode == BattleArena.Mode.COOP_BOSS and boss_defeated:
            boss_details = BOSS_CATALOG.get(arena.boss_archetype, {})
            base_xp = 180 + boss_details.get("xp_bonus", 0)
            xp_multiplier = DIFFICULTY_XP_MULTIPLIERS[arena.difficulty]
            xp_earned = int(Decimal(base_xp) * xp_multiplier)
        else:
            xp_earned = 150 if is_winner else 60
            if (
                arena.mode in {
                    BattleArena.Mode.DUEL_1V1,
                    BattleArena.Mode.COLISEUM_GROUP,
                }
                and _meets_difficulty_effort_target(participant)
            ):
                xp_earned += DIFFICULTY_XP_BONUSES[arena.difficulty]
        warrior = get_warrior_profile(participant.user)
        warrior.xp += xp_earned
        if is_winner:
            warrior.wins_count += 1
        warrior.save(update_fields=["xp", "wins_count"])
        participant.is_winner = is_winner
        participant.xp_earned = xp_earned
        participant.save(update_fields=["is_winner", "xp_earned"])

    arena.rewards_granted = True
    arena.save(update_fields=["status", "rewards_granted", "updated_at"])
    if arena.mode == BattleArena.Mode.SQUAD_WAR:
        both_teams_joined = bool(
            squad_statistics["A"]["joined_count"]
            and squad_statistics["B"]["joined_count"]
        )
        if not both_teams_joined:
            message = (
                "La Guerra de Escuadrones terminó sin participación rival; "
                "no se otorgaron victorias ni experiencia."
            )
            squad_mvp_id = None
        elif squad_winner_team:
            winning_team = squad_statistics[squad_winner_team]
            mvp_name = (
                get_warrior_profile(
                    next(p.user for p in joined if p.user_id == squad_mvp_id)
                ).display_name
                if squad_mvp_id is not None
                else "sin MVP"
            )
            message = (
                f"{winning_team['name']} ganó con promedio "
                f"{winning_team['avg_score']:.1f}. MVP: {mvp_name}."
            )
        else:
            mvp_name = (
                get_warrior_profile(
                    next(p.user for p in joined if p.user_id == squad_mvp_id)
                ).display_name
                if squad_mvp_id is not None
                else "sin MVP"
            )
            message = f"Guerra de Escuadrones empatada. MVP: {mvp_name}."
    elif arena.mode == BattleArena.Mode.COOP_BOSS:
        boss_name = BOSS_CATALOG.get(arena.boss_archetype, {}).get(
            "name",
            arena.boss_archetype,
        )
        message = (
            (
                f"¡El escuadrón derrotó a {boss_name}, un Dios del Panteón!"
                if arena.boss_tier == BattleArena.BossTier.GOD
                else f"¡El escuadrón derrotó a {boss_name} y completó la Arena!"
            )
            if boss_defeated
            else "La Arena terminó; el jefe resistió esta vez."
        )
    elif len(winners) > 1:
        message = "La Arena terminó en empate."
    elif winners:
        winner_name = get_warrior_profile(winners[0].user).display_name
        message = f"{winner_name} ganó la Arena."
    else:
        message = "La Arena terminó sin puntuaciones registradas."
    ArenaEvent.objects.create(
        arena=arena,
        kind=ArenaEvent.Kind.ARENA_FINISHED,
        message=message[:240],
        metadata={
            "winner_participant_ids": [p.id for p in winners],
            "boss_defeated": boss_defeated,
            "boss_tier": arena.boss_tier,
            "difficulty": arena.difficulty,
            **(
                {
                    "winner_team": squad_winner_team or "",
                    "is_underdog_victory": is_underdog_victory,
                    "mvp_user_id": squad_mvp_id,
                    "team_a": squad_statistics["A"],
                    "team_b": squad_statistics["B"],
                }
                if squad_statistics is not None
                else {}
            ),
        },
    )
    for participant in joined:
        _create_notification(
            recipient=participant.user,
            actor=None,
            kind=InAppNotification.Kind.ARENA_FINISHED,
            title="Arena finalizada",
            body=(
                "¡Victoria! Derrotaron al jefe."
                if arena.mode == BattleArena.Mode.COOP_BOSS and boss_defeated
                else message
            ),
            payload={
                "arena_id": arena.id,
                "is_winner": participant.is_winner,
                "xp_earned": participant.xp_earned,
            },
        )
    for participant in joined:
        evaluate_and_grant_medals(participant.user, arena=arena)


@transaction.atomic
def sync_arena_scores(arena):
    arena = BattleArena.objects.select_for_update().get(pk=arena.pk)
    if (
        arena.status != BattleArena.Status.ACTIVE
        or arena.starts_at is None
        or arena.ends_at is None
    ):
        return arena
    today = timezone.localdate()
    end_date = min(today, arena.ends_at)
    participants = list(
        ArenaParticipant.objects.select_for_update()
        .filter(arena=arena, status=ArenaParticipant.Status.JOINED)
        .select_related("user")
        .order_by("id")
    )
    previous_scores = {
        participant.id: Decimal(str(participant.score or 0))
        for participant in participants
    }
    for participant in participants:
        score, sessions_count = _participant_score(arena, participant, end_date)
        old_score = previous_scores[participant.id]
        score_changed = score != old_score
        sessions_changed = participant.sessions_count != sessions_count
        if score_changed or sessions_changed:
            participant.score = float(score)
            participant.sessions_count = sessions_count
            participant.save(update_fields=["score", "sessions_count"])
        if score > old_score:
            _create_progress_event(arena, participant, score - old_score)

    _sync_overtake(arena, previous_scores, participants)
    _sync_boss_milestones(arena, participants)
    boss_damage = sum((Decimal(str(p.score)) for p in participants), ZERO)
    boss_defeated = (
        arena.mode == BattleArena.Mode.COOP_BOSS
        and boss_damage >= arena.boss_target_points
    )
    if today > arena.ends_at or boss_defeated:
        _finish_battle_arena(arena, participants, boss_defeated=boss_defeated)
    return arena


def _participant_payload(participant):
    warrior = get_warrior_profile(participant.user)
    return {
        "id": participant.id,
        "user_id": participant.user_id,
        "team": participant.team,
        "status": participant.status,
        "score": participant.score,
        "sessions_count": participant.sessions_count,
        "is_winner": participant.is_winner,
        "xp_earned": participant.xp_earned,
        "joined_at": participant.joined_at.isoformat() if participant.joined_at else None,
        "warrior_profile": {
            "display_name": warrior.display_name,
            "civilization": warrior.civilization,
            "archetype": warrior.archetype,
            "level": warrior.level,
            "xp": warrior.xp,
            "rank_title": warrior.rank_title,
            "featured_medals": featured_medals(warrior.user),
        },
    }


def battle_arena_payload(arena, viewer, *, include_feed=False):
    participants = list(
        arena.participants.select_related("user").order_by("-score", "id")
    )
    participant_payloads = [_participant_payload(p) for p in participants]
    joined = [
        p for p in participants if p.status == ArenaParticipant.Status.JOINED
    ]
    viewer_participant = next((p for p in participants if p.user_id == viewer.id), None)
    viewer_position = None
    if viewer_participant and viewer_participant.status == ArenaParticipant.Status.JOINED:
        viewer_position = 1 + sum(
            1 for other in joined if other.score > viewer_participant.score
        )
    can_cancel = bool(
        viewer_participant
        and viewer.id == arena.creator_id
        and (
            arena.status == BattleArena.Status.PENDING
            or (
                arena.status == BattleArena.Status.ACTIVE
                and not any(p.user_id != viewer.id for p in joined)
            )
        )
    )
    today = timezone.localdate()
    days_remaining = (
        max(0, (arena.ends_at - today).days + 1)
        if arena.ends_at is not None and arena.status == BattleArena.Status.ACTIVE
        else 0
    )
    damage_points = sum((Decimal(str(p.score)) for p in joined), ZERO)
    boss = None
    if arena.mode == BattleArena.Mode.COOP_BOSS:
        target = arena.boss_target_points
        boss_details = BOSS_CATALOG.get(arena.boss_archetype, {})
        boss = {
            "archetype": arena.boss_archetype,
            "name": boss_details.get("name", arena.boss_archetype),
            "civilization": boss_details.get("civilization"),
            "tier": arena.boss_tier,
            "title_epithet": boss_details.get("title_epithet", ""),
            "lore_short": boss_details.get("lore_short", ""),
            "hp_multiplier": float(boss_details.get("hp_multiplier", Decimal("1.0"))),
            "xp_bonus": boss_details.get("xp_bonus", 0),
            "target_points": target,
            "damage_points": float(damage_points),
            "remaining_points": float(max(ZERO, Decimal(target) - damage_points)),
            "health_percent": (
                max(0, min(100, 100 - float(damage_points / target * 100)))
                if target > 0
                else 100
            ),
        }
    squad_summary = None
    if arena.mode == BattleArena.Mode.SQUAD_WAR:
        squad_statistics = _squad_team_statistics(arena, participants)
        squad_summary = {
            "team_a": squad_statistics["A"],
            "team_b": squad_statistics["B"],
            "leading_team": arena.leading_team,
            "mvp_user_id": _squad_mvp_user_id(participants),
            "is_asymmetric": squad_statistics["is_asymmetric"],
            "scoring_rule": "average_per_active_warrior",
        }
    boss_victories = get_warrior_profile(viewer).boss_victories_count
    payload = {
        "id": arena.id,
        "title": arena.title,
        "mode": arena.mode,
        "metric": arena.metric,
        "status": arena.status,
        "duration_days": arena.duration_days,
        "starts_at": arena.starts_at.isoformat() if arena.starts_at else None,
        "ends_at": arena.ends_at.isoformat() if arena.ends_at else None,
        "days_remaining": days_remaining,
        "boss": boss,
        "squad_summary": squad_summary,
        "boss_tier": arena.boss_tier,
        "difficulty": arena.difficulty,
        "difficulty_label": arena.get_difficulty_display(),
        "difficulty_target": difficulty_target_payload(
            arena.metric,
            arena.difficulty,
            arena.duration_days,
        ),
        "boss_progress": {
            "boss_victories_count": boss_victories,
            "threshold": GOD_UNLOCK_THRESHOLD,
            "gods_unlocked": boss_victories >= GOD_UNLOCK_THRESHOLD,
            "gods_unlock_remaining": max(
                0,
                GOD_UNLOCK_THRESHOLD - boss_victories,
            ),
        },
        "boss_target_points": arena.boss_target_points,
        "rewards_granted": arena.rewards_granted,
        "position": viewer_position,
        "can_cancel": can_cancel,
        "participants": participant_payloads,
        "viewer_participant_id": (
            viewer_participant.id if viewer_participant else None
        ),
    }
    if include_feed:
        events = arena.events.select_related("actor").order_by("-created_at", "-id")[:30]
        payload["feed"] = [
            {
                "id": event.id,
                "kind": event.kind,
                "message": event.message,
                "points_delta": event.points_delta,
                "metadata": event.metadata,
                "created_at": event.created_at.isoformat(),
                "actor_display_name": (
                    get_warrior_profile(event.actor).display_name
                    if event.actor_id
                    else None
                ),
            }
            for event in events
        ]
    return payload
