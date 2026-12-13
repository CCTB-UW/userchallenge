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
        
def add_User_Link(challenge_id, user_id=None):
    if user_id is None:
        user_id = get_current_user().id
    if UserChallenges.query.filter_by(challenge=challenge_id, user=user_id).first():
        return
    userchallenge = UserChallenges(user_id,challenge_id,datetime.datetime.utcnow())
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
        if user_owns_challenge(kwargs.get("challenge_id")):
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

def user_owns_challenge(challenge_id):
    """
    Returns True if the current user created the given challenge (or is an admin)
    """
    if is_admin():
        return True
    user = get_current_user()
    if user is None or challenge_id is None:
        return False
    try:
        challenge_id = int(challenge_id)
    except (TypeError, ValueError):
        return False
    link = UserChallenges.query.filter_by(challenge=challenge_id, user=user.id).first()
    return link is not None


def require_challenge_owner(challenge_id):
    """
    Aborts with 403 unless the current user created the challenge (or is an admin)
    """
    if not user_owns_challenge(challenge_id):
        abort(403)


def challenge_id_from(data):
    """
    Returns the challenge id referenced by a request body, accepting both of the
    keys CTFd uses ("challenge_id" and "challenge")
    """
    if not data:
        return None
    value = data.get("challenge_id")
    if value is None:
        value = data.get("challenge")
    return value


def require_body_challenge_owner(data):
    """
    For updates: if the request body (re)targets a challenge, the user must own it
    """
    if data and ("challenge_id" in data or "challenge" in data):
        require_challenge_owner(challenge_id_from(data))


def user_owns_file(file_id):
    """
    A user owns a file if they uploaded it, or if it is attached to one of their
    challenges or to the solution of one of their challenges
    """
    from CTFd.models import Files, Solutions

    if is_admin():
        return True
    user = get_current_user()
    if user is None:
        return False
    if UserFiles.query.filter_by(user_id=user.id, file_id=file_id).first():
        return True
    f = Files.query.filter_by(id=file_id).first()
    if f is None:
        return False
    if f.type == "challenge":
        return user_owns_challenge(getattr(f, "challenge_id", None))
    if f.type == "solution":
        solution = Solutions.query.filter_by(
            id=getattr(f, "solution_id", None)
        ).first()
        return solution is not None and user_owns_challenge(solution.challenge_id)
    return False


_columns_ensured = False


def _ensure_userchallenge_columns():
    """Adds the date/changed columns on old databases (once per process)"""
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
    """
    Authors, creation date and last change for many challenges in one query.
    """
    from CTFd.models import Users

    challenge_ids = list(dict.fromkeys(challenge_ids))
    if not challenge_ids:
        return {}

    _ensure_userchallenge_columns()
    links = (
        db.session.query(
            UserChallenges.challenge,
            Users.id,
            Users.name,
            UserChallenges.date,
            UserChallenges.changed,
        )
        .outerjoin(Users, Users.id == UserChallenges.user)
        .filter(UserChallenges.challenge.in_(list(challenge_ids)))
        .all()
    )
    found = {}
    for challenge_id, user_id, name, date, changed in links:
        info = found.setdefault(
            challenge_id, {"authors": set(), "users": {}, "dates": [], "changes": []}
        )
        if name is not None:
            info["authors"].add(name)
            info["users"][user_id] = name
        if date is not None:
            info["dates"].append(date)
        if changed is not None:
            info["changes"].append(changed)

    infos = {}
    for challenge_id in challenge_ids:
        info = found.get(challenge_id)
        authors = sorted(info["authors"]) if info else []
        users = info["users"] if info else {}
        dates = info["dates"] if info else []
        changes = info["changes"] if info else []
        creation = min(dates) if dates else "no date saved"
        infos[challenge_id] = {
            "author": ", ".join(authors) if authors else "system-created",
            "users": [
                {"id": uid, "name": name}
                for uid, name in sorted(users.items(), key=lambda u: u[1])
            ],
            "creation": creation,
            "lastChanged": max(changes) if changes else creation,
        }
    return infos
