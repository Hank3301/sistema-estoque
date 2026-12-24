from flask import Blueprint, render_template

bp = Blueprint("main", __name__)


@bp.get("/")
def index():
    """Página inicial mínima (será substituída pela UI na etapa 2)."""
    return render_template("index.html")
