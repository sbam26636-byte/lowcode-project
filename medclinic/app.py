from pathlib import Path

from flask import Flask, render_template

import db


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(DATABASE=Path(app.instance_path) / "medclinic.sqlite3")
    if test_config is not None:
        app.config.update(test_config)

    db.init_app(app)

    @app.get("/")
    def home():
        return render_template("index.html")

    @app.get("/login")
    def login():
        return render_template("login.html")

    return app


app = create_app()

if __name__ == "__main__":
    app.run()