from flask import abort, request
from sqlalchemy.exc import IntegrityError

from CTFd.models import SolutionFiles, Solutions, SolutionUnlocks, db
from CTFd.plugins.userchallenge.utils import (
    ReadOnly,
    setLastChanged,
    user_owns_challenge,
    userChallenge_allowed,
)
from CTFd.schemas.solutions import SolutionSchema
from CTFd.utils.uploads import delete_file


def _get_owned_solution(solution_id):
    solution = Solutions.query.filter_by(id=solution_id).first_or_404()
    if not user_owns_challenge(solution.challenge_id):
        abort(403)
    return solution


def load(app):
    @app.route("/userchallenge/api/solutions", methods=["POST"])
    @userChallenge_allowed
    @ReadOnly
    def createSolution():
        req = request.get_json() or {}
        challenge_id = req.get("challenge_id")
        if not user_owns_challenge(challenge_id):
            abort(403)

        if req.get("state") is None:
            req["state"] = "hidden"

        solution = Solutions(
            challenge_id=challenge_id,
            content=req.get("content"),
            state=req["state"],
        )
        db.session.add(solution)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            return {
                "success": False,
                "errors": {
                    "challenge_id": ["A solution for this challenge already exists"]
                },
            }, 400

        setLastChanged(challenge_id)
        response = SolutionSchema(view="admin").dump(solution)
        db.session.close()
        return {"success": True, "data": response.data}

    @app.route("/userchallenge/api/solutions/<int:solution_id>", methods=["GET"])
    @userChallenge_allowed
    def getSolution(solution_id):
        solution = _get_owned_solution(solution_id)
        response = SolutionSchema(view="admin").dump(solution)
        if response.errors:
            return {"success": False, "errors": response.errors}, 400
        return {"success": True, "data": response.data}

    @app.route("/userchallenge/api/solutions/<int:solution_id>", methods=["PATCH"])
    @userChallenge_allowed
    @ReadOnly
    def patchSolution(solution_id):
        solution = _get_owned_solution(solution_id)
        req = request.get_json() or {}
        # Never allow moving a solution to another challenge
        req.pop("challenge_id", None)
        req.pop("id", None)

        schema = SolutionSchema(view="admin", partial=True)
        response = schema.load(req, instance=solution, partial=True)
        if response.errors:
            return {"success": False, "errors": response.errors}, 400

        db.session.commit()
        setLastChanged(solution.challenge_id)
        response = schema.dump(solution)
        db.session.close()
        return {"success": True, "data": response.data}

    @app.route("/userchallenge/api/solutions/<int:solution_id>", methods=["DELETE"])
    @userChallenge_allowed
    @ReadOnly
    def deleteSolution(solution_id):
        solution = _get_owned_solution(solution_id)

        # SolutionFiles do not cascade on delete
        for f in SolutionFiles.query.filter_by(solution_id=solution.id).all():
            delete_file(f.id)
        SolutionUnlocks.query.filter_by(target=solution.id).delete()

        challenge_id = solution.challenge_id
        db.session.delete(solution)
        db.session.commit()
        setLastChanged(challenge_id)
        return {"success": True}
