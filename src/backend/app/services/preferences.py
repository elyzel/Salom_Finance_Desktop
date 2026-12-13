from sqlalchemy.orm import Session

from app.models.entities import UserPreference


def get_theme_mode(db: Session, user_id: int) -> str:
    preference = db.get(UserPreference, user_id)
    return preference.theme_mode if preference else "system"


def set_theme_mode(db: Session, user_id: int, mode: str) -> str:
    preference = db.get(UserPreference, user_id)
    if preference:
        preference.theme_mode = mode
    else:
        db.add(UserPreference(user_id=user_id, theme_mode=mode))
    db.commit()
    return mode
