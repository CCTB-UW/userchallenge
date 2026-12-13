import functools

from flask import abort, render_template, request, url_for
from sqlalchemy.sql import and_

from CTFd.cache import clear_challenges, clear_standings
from CTFd.exceptions.challenges import ChallengeUpdateException
from CTFd.models import Challenges, Hints, HintUnlocks, Solves, Submissions, Users, db
from CTFd.plugins.challenges import get_chal_class
from CTFd.plugins.userchallenge.utils import (
    ReadOnly,
    UserChallenges,
    add_User_Link,
    getAllUserChallenges,
    owned_by_user,
    setLastChanged,
    userChallenge_allowed,
    user_owns_challenge,
)
from CTFd.schemas.challenges import ChallengeSchema
from CTFd.schemas.tags import TagSchema
from CTFd.utils import config, get_config
from CTFd.utils.challenges import (
    get_solve_counts_for_challenges,
    get_solve_ids_for_user_id,
)
from CTFd.utils.config.visibility import (
    accounts_visible,
    challenges_visible,
    scores_visible,
)
from CTFd.utils.dates import ctf_ended
from CTFd.utils.decorators import admins_only
from CTFd.utils.logging import log
from CTFd.utils.security.signing import serialize
from CTFd.utils.user import authed, get_current_team, get_current_user, is_admin


def load(app):
    @app.route('/userchallenge/api/challenges/',methods=['POST'])
    @userChallenge_allowed
    @ReadOnly
    def challengepost():
        data = request.form or request.get_json()

        # Load data through schema for validation but not for insertion
        schema = ChallengeSchema()
        response = schema.load(data)
        if response.errors:
            return {"success": False, "errors": response.errors}, 400

        challenge_type = data["type"]
        challenge_class = get_chal_class(challenge_type)
        challenge = challenge_class.create(request)

        add_User_Link(challenge.id)

        response = challenge_class.read(challenge)

        clear_challenges()

        return {"success": True, "data": response}

    @app.route('/userchallenge/api/challenges/',methods=['GET'])
    def getChallenges():

        # Get a cached mapping of challenge_id to solve_count
        solve_counts = get_solve_counts_for_challenges(admin=True)

        # Get list of solve_ids for current user
        if authed():
            user = get_current_user()
            user_solves = get_solve_ids_for_user_id(user_id=user.id)
        else:
            user_solves = set()

        # Aggregate the query results into the hashes defined at the top of
        # this block for later use
        if scores_visible() and accounts_visible():
            solve_count_dfl = 0
        else:
            # Empty out the solves_count if we're hiding scores/accounts
            solve_counts = {}
            # This is necessary to match the challenge detail API which returns
            # `None` for the solve count if visiblity checks fail
            solve_count_dfl = None

        chal_q = getAllUserChallenges(False,False)

        # Iterate through the list of challenges, adding to the object which
        # will be JSONified back to the client
        response = []
        tag_schema = TagSchema(view="user", many=True)

        # Gather all challenge IDs so that we can determine invalid challenge prereqs
        all_challenge_ids = {
            c.id for c in Challenges.query.with_entities(Challenges.id).all()
        }
        for challenge in chal_q:
            if challenge.requirements:
                requirements = challenge.requirements.get("prerequisites", [])
                anonymize = challenge.requirements.get("anonymize")
                prereqs = set(requirements).intersection(all_challenge_ids)
                if user_solves >= prereqs or is_admin():
                    pass
                else:
                    if anonymize:
                        response.append(
                            {
                                "id": challenge.id,
                                "type": "hidden",
                                "name": "???",
                                "value": 0,
                                "solves": None,
                                "solved_by_me": False,
                                "category": "???",
                                "tags": [],
                                "template": "",
                                "script": "",
                            }
                        )
                    # Fallthrough to continue
                    continue

            try:
                challenge_type = get_chal_class(challenge.type)
            except KeyError:
                # Challenge type does not exist. Fall through to next challenge.
                continue

            # Challenge passes all checks, add it to response
            response.append(
                {
                    "id": challenge.id,
                    "type": challenge_type.name,
                    "name": challenge.name,
                    "value": challenge.value,
                    "solves": solve_counts.get(challenge.id, solve_count_dfl),
                    "solved_by_me": challenge.id in user_solves,
                    "category": challenge.category,
                    "tags": tag_schema.dump(challenge.tags).data,
                    "template": challenge_type.templates["view"],
                    "script": challenge_type.scripts["view"],
                }
            )

        db.session.close()
        return {"success": True, "data": response}

    ## singular challenge
    @app.route('/userchallenge/api/challenges/<challenge_id>',methods=['PATCH'])
    @userChallenge_allowed
    @owned_by_user
    @ReadOnly
    def idchallpatch(challenge_id):
        data = request.get_json()
        # Not a challenge column: pop it from the cached JSON so the schema and
        # challenge_class.update() (which re-reads request.get_json()) never see it
        add_ids = data.pop("users", None)
        remove_ids = data.pop("removed_users", None)
        if (add_ids is not None or remove_ids is not None) and not is_admin():
            abort(403)
        try:
            add_ids = {int(i) for i in add_ids or []}
            remove_ids = {int(i) for i in remove_ids or []} - add_ids
        except (TypeError, ValueError):
            return {"success": False, "errors": {"users": ["Invalid user id"]}}, 400

        # Load data through schema for validation but not for insertion
        schema = ChallengeSchema()
        response = schema.load(data)
        if response.errors:
            return {"success": False, "errors": response.errors}, 400

        challenge = Challenges.query.filter_by(id=challenge_id).first_or_404()
        challenge_class = get_chal_class(challenge.type)
        try:
            challenge = challenge_class.update(challenge, request)
        except ChallengeUpdateException as e:
            return {"success": False, "errors": {"": [str(e)]}}, 500
        response = challenge_class.read(challenge)

        if remove_ids:
            UserChallenges.query.filter(
                UserChallenges.challenge == challenge.id,
                UserChallenges.user.in_(remove_ids),
            ).delete(synchronize_session=False)
            db.session.commit()
        if add_ids:
            for (user_id,) in db.session.query(Users.id).filter(Users.id.in_(add_ids)):
                add_User_Link(challenge.id, user_id)

        setLastChanged(challenge_id)

        clear_standings()
        clear_challenges()

        return {"success": True, "data": response}
    
    @app.route('/userchallenge/api/challenges/<challenge_id>',methods=['GET'])
    @userChallenge_allowed
    @owned_by_user
    def idchallget(challenge_id):
        # Access is restricted to the creator (or an admin) by @owned_by_user, so
        # hidden challenges and unmet prerequisites must not block them here
        chal = Challenges.query.filter(Challenges.id == challenge_id).first_or_404()

        try:
            chal_class = get_chal_class(chal.type)
        except KeyError:
            abort(
                500,
                f"The underlying challenge type ({chal.type}) is not installed. This challenge can not be loaded.",
            )

        tags = [
            tag["value"] for tag in TagSchema("user", many=True).dump(chal.tags).data
        ]

        unlocked_hints = set()
        hints = []
        if authed():
            user = get_current_user()
            team = get_current_team()

            # TODO: Convert this into a re-useable decorator
            if is_admin():
                pass
            else:
                if config.is_teams_mode() and team is None:
                    abort(403)

            unlocked_hints = {
                u.target
                for u in HintUnlocks.query.filter_by(
                    type="hints", account_id=user.account_id
                )
            }
            files = []
            for f in chal.files:
                token = {
                    "user_id": user.id,
                    "team_id": team.id if team else None,
                    "file_id": f.id,
                }
                files.append(
                    url_for("views.files", path=f.location, token=serialize(token))
                )
        else:
            files = [url_for("views.files", path=f.location) for f in chal.files]

        for hint in Hints.query.filter_by(challenge_id=chal.id).all():
            if hint.id in unlocked_hints or ctf_ended():
                hints.append(
                    {"id": hint.id, "cost": hint.cost, "content": hint.content}
                )
            else:
                hints.append({"id": hint.id, "cost": hint.cost})

        response = chal_class.read(challenge=chal)

        # Get list of solve_ids for current user
        if authed():
            user = get_current_user()
            user_solves = get_solve_ids_for_user_id(user_id=user.id)
        else:
            user_solves = []

        solves_count = get_solve_counts_for_challenges(challenge_id=chal.id)
        if solves_count:
            challenge_id = chal.id
            solve_count = solves_count.get(chal.id)
            solved_by_user = challenge_id in user_solves
        else:
            solve_count, solved_by_user = 0, False

        # Hide solve counts if we are hiding solves/accounts
        if scores_visible() is False or accounts_visible() is False:
            solve_count = None

        if authed():
            # Get current attempts for the user
            attempts = Submissions.query.filter_by(
                account_id=user.account_id, challenge_id=challenge_id
            ).count()
        else:
            attempts = 0

        response["solves"] = solve_count
        response["solved_by_me"] = solved_by_user
        response["attempts"] = attempts
        response["files"] = files
        response["tags"] = tags
        response["hints"] = hints

        response["view"] = render_template(
            chal_class.templates["view"].lstrip("/"),
            solves=solve_count,
            solved_by_me=solved_by_user,
            files=files,
            tags=tags,
            hints=[Hints(**h) for h in hints],
            max_attempts=chal.max_attempts,
            attempts=attempts,
            challenge=chal,
        )
        
        db.session.close()


        return {"success": True, "data": response}


    @ReadOnly
    def delete_userchallenge(challenge_id):
        if request.method == "DELETE":
            #delete UserChallenge reference
            query = UserChallenges.query.filter_by(challenge=challenge_id)
            userchal = query.first()
            if userchal:
                query.delete()
                db.session.commit()


    @app.route('/userchallenge/api/challenges/<challenge_id>',methods=['DELETE'])
    @userChallenge_allowed
    @owned_by_user
    @ReadOnly
    def delete_challenge(challenge_id):
        delete_userchallenge(challenge_id)
        challenge = Challenges.query.filter_by(id=challenge_id).first_or_404()
        chal_class = get_chal_class(challenge.type)
        chal_class.delete(challenge)

        clear_standings()
        clear_challenges()
        return {"success": True}

    @app.route('/userchallenge/challenges/preview/<challenge_id>')
    @userChallenge_allowed
    @owned_by_user
    def render_preview(challenge_id):
        challenge = Challenges.query.filter_by(id=challenge_id).first_or_404()
        chal_class = get_chal_class(challenge.type)
        user = get_current_user()
        team = get_current_team()

        files = []
        for f in challenge.files:
            token = {
                "user_id": user.id,
                "team_id": team.id if team else None,
                "file_id": f.id,
            }
            files.append(url_for("views.files", path=f.location, token=serialize(token)))

        tags = [
            tag["value"] for tag in TagSchema("user", many=True).dump(challenge.tags).data
        ]

        content = render_template(
            chal_class.templates["view"].lstrip("/"),
            solves=None,
            solved_by_me=False,
            files=files,
            tags=tags,
            hints=challenge.hints,
            max_attempts=challenge.max_attempts,
            attempts=0,
            challenge=challenge,
        )
        return render_template(
            "userPreview.html", content=content, challenge=challenge
        )

    owner_challenge_view = idchallget

    def owner_preview_challenge(challenge_id):
        """
        Lets the creator of a user challenge open it from the preview page
        (/userchallenge/challenges/preview/<id>) while it's hidden or locked,
        which core's GET /api/v1/challenges/<id> answers with a 404 for
        everyone but admins. Returns None for every other request, like
        owner_preview_attempt in attempts.py.
        """
        if is_admin() or not get_config("allowUserChallenges") or not authed():
            return None
        if not user_owns_challenge(challenge_id):
            return None
        challenge = Challenges.query.filter_by(id=challenge_id).first()
        if challenge is None or challenge.state not in ("hidden", "locked"):
            return None
        return owner_challenge_view(challenge_id=challenge_id)

    # Wrap core's Resource method instead of app.view_functions: the hooks
    # other plugins registered on api.challenges_challenge (LLMObfuscate,
    # challengeSeries, mathjaxRender, ...) wrap the view function, so they
    # still run on top of the owner preview response.
    from CTFd.api.v1.challenges import Challenge as ChallengeResource

    original_get = ChallengeResource.get

    @functools.wraps(original_get)
    def get_with_owner_preview(self, challenge_id):
        preview = owner_preview_challenge(challenge_id)
        if preview is not None:
            return preview
        return original_get(self, challenge_id)

    ChallengeResource.get = get_with_owner_preview
