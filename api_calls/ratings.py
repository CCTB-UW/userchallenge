from flask import abort, request

from CTFd.models import Ratings
from CTFd.plugins.userchallenge.utils import user_owns_challenge, userChallenge_allowed
from CTFd.schemas.ratings import RatingSchema
from CTFd.utils.challenges import get_rating_average_for_challenge_id


def load(app):
    @app.route(
        "/userchallenge/api/challenges/<int:challenge_id>/ratings", methods=["GET"]
    )
    @userChallenge_allowed
    def getChallengeRatings(challenge_id):
        if not user_owns_challenge(challenge_id):
            abort(403)

        page = request.args.get("page", 1, type=int)
        paginated = (
            Ratings.query.filter(Ratings.challenge_id == challenge_id)
            .order_by(Ratings.id.desc())
            .paginate(page=page, max_per_page=50, error_out=False)
        )

        ratings = RatingSchema(view="admin", many=True).dump(paginated.items)
        if ratings.errors:
            return {"success": False, "errors": ratings.errors}, 400

        info = get_rating_average_for_challenge_id(challenge_id)
        return {
            "meta": {
                "pagination": {
                    "page": paginated.page,
                    "next": paginated.next_num,
                    "prev": paginated.prev_num,
                    "pages": paginated.pages,
                    "per_page": paginated.per_page,
                    "total": paginated.total,
                },
                "summary": {"up": info.up, "down": info.down, "count": info.count},
            },
            "success": True,
            "data": ratings.data,
        }
