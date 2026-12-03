from CTFd.models import Modules
from CTFd.plugins.userchallenge.utils import userChallenge_allowed


def load(app):
    @app.route("/userchallenge/api/modules", methods=["GET"])
    @userChallenge_allowed
    def getModules():
        # Only expose what is needed to pick a module for a challenge
        modules = Modules.query.order_by(Modules.id.asc()).all()
        return {
            "success": True,
            "data": [{"id": m.id, "name": m.name} for m in modules],
        }
