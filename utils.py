import datetime
import functools

from flask import abort, redirect, request, url_for
from sqlalchemy import inspect

from CTFd.models import Challenges, db
from CTFd.utils import get_config
from CTFd.utils.user import get_current_user, is_admin


class UserChallenges(db.Model):
    __tablename__ = "UserChallenges"
    id = db.Column(db.Integer, primary_key=True)
    user = db.Column(db.Integer,db.ForeignKey('users.id', ondelete='CASCADE', onupdate='CASCADE'))
    challenge = db.Column(db.Integer,db.ForeignKey('challenges.id', ondelete='CASCADE', onupdate='CASCADE'))
    date = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    changed = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    def __init__(self,user,challenge,date):
        self.user = user
        self.challenge = challenge
        self.date = date


class UserFiles(db.Model):
    __tablename__ = "UserFiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"))
    file_id = db.Column(db.Integer, db.ForeignKey("files.id", ondelete="CASCADE"))
    
    def __init__(self,user,file):
            self.user_id = user
            self.file_id = file
        
def add_User_Link(challenge_id):
    userchallenge = UserChallenges(get_current_user().id,challenge_id,datetime.datetime.utcnow())
    db.session.add(userchallenge)
    db.session.commit()

def userChallenge_allowed(f):
    """
    Decorator that requires the user to be authed and userchallenges to be active
    :param f:
    :return:
    """

    @functools.wraps(f)
    def userChallenge_wrapper(*args, **kwargs):
        value = get_config('allowUserChallenges')

        if (value and get_current_user()) or is_admin():
            return f(*args, **kwargs)
        else:
            if request.content_type == "application/json":
                abort(403)
            else:
                return redirect(url_for("auth.login", next=request.full_path))
    return userChallenge_wrapper

def owned_by_user(f):
    """
    Decorator that requires the accessed challenge to be registered under the user's name
    :param f:
    :return:
    """
    @functools.wraps(f)
    def is_owned_wrapper(*args, **kwargs):
        user = get_current_user()
        owned = (
            user is not None
            and UserChallenges.query.filter_by(
                challenge=kwargs.get("challenge_id"), user=user.id
            ).first()
            is not None
        )
        if owned or is_admin():
            return f(*args, **kwargs)
        else:
            if request.content_type == "application/json":
                abort(403)
            else:
                return redirect(url_for("auth.login", next=request.full_path))
    return is_owned_wrapper

def getAllUserChallenges(q,field):
    filters =[]
    
    if q:
        # The field exists as an exposed column
        if Challenges.__mapper__.has_property(field):
            filters.append(getattr(Challenges, field).like("%{}%".format(q)))

    filters.append(getattr(UserChallenges,'user').like(get_current_user().id))

    query = db.session.query(UserChallenges.challenge).filter(*filters)
    challenge_ids_raw = query.all()
    challenge_ids = []
    for chal in challenge_ids_raw:
        challenge_ids.append(chal[0])        
    challenges = Challenges.query.filter(Challenges.id.in_(challenge_ids)).all()
    return challenges

_columns_ensured = False


def _ensure_userchallenge_columns():
    global _columns_ensured
    if _columns_ensured:
        return
    table = UserChallenges.__table__
    inspector = inspect(db.engine)
    existing_columns = {column["name"] for column in inspector.get_columns(table.name)}
    identifier_preparer = db.engine.dialect.identifier_preparer
    table_name = identifier_preparer.quote(table.name)
    for column_name in ("date", "changed"):
        if column_name not in existing_columns:
            column = table.columns[column_name]
            quoted_column = identifier_preparer.quote(column.name)
            column_type = column.type.compile(dialect=db.engine.dialect)
            db.session.execute(
                f"ALTER TABLE {table_name} ADD COLUMN {quoted_column} {column_type}"
            )
    db.session.commit()
    _columns_ensured = True


def getChallengeInfos(challenge_ids):
    """Return all owners and date metadata for the requested challenges."""
    from CTFd.models import Users

    challenge_ids = list(dict.fromkeys(challenge_ids))
    if not challenge_ids:
        return {}

    _ensure_userchallenge_columns()
    links = (
        db.session.query(
            UserChallenges.challenge,
            Users.name,
            UserChallenges.date,
            UserChallenges.changed,
        )
        .outerjoin(Users, Users.id == UserChallenges.user)
        .filter(UserChallenges.challenge.in_(challenge_ids))
        .all()
    )
    found = {}
    for challenge_id, name, date, changed in links:
        info = found.setdefault(
            challenge_id, {"authors": set(), "dates": [], "changes": []}
        )
        if name is not None:
            info["authors"].add(name)
        if date is not None:
            info["dates"].append(date)
        if changed is not None:
            info["changes"].append(changed)

    infos = {}
    for challenge_id in challenge_ids:
        info = found.get(challenge_id)
        authors = sorted(info["authors"]) if info else []
        dates = info["dates"] if info else []
        changes = info["changes"] if info else []
        creation = min(dates) if dates else "no date saved"
        infos[challenge_id] = {
            "author": ", ".join(authors) if authors else "system-created",
            "creation": creation,
            "lastChanged": max(changes) if changes else creation,
        }
    return infos


def setLastChanged(id):
    _ensure_userchallenge_columns()
    db.session.query(UserChallenges).filter_by(challenge=id).update(
        {UserChallenges.changed: datetime.datetime.utcnow()},
        synchronize_session=False,
    )
    db.session.commit()

def isReadOnly():
    return get_config('isReadOnlyUserChallenges')

def showLink():
    if get_config('allowUserChallenges'):
        if isReadOnly() and not getAllUserChallenges("",""):
            return False
        else:
            return True
    else:
        return False

def ReadOnly(f):
    """
    Decorator that prevents the user from making changes if the read only setting is enabled, but allows admins to bypass this restriction
    :param f:
    :return:
    """
    @functools.wraps(f)
    def is_owned_wrapper(*args, **kwargs):
        if not isReadOnly() or is_admin():
            return f(*args, **kwargs)
        else:
            return{
                    "success": True,
                    "errors": "Read Only Upload Forbidden",
                }, 200
    return is_owned_wrapper