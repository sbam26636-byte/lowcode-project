from datetime import date
from pathlib import Path
from secrets import compare_digest, token_hex

from flask import Flask, abort, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

import db


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        DATABASE=Path(app.instance_path) / "medclinic.sqlite3",
        SECRET_KEY=token_hex(32),
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config is not None:
        app.config.update(test_config)

    db.init_app(app)

    def form_token():
        return session.setdefault("form_token", token_hex(32))

    def check_form_token():
        expected = session.get("form_token", "")
        submitted = request.form.get("form_token", "")
        if not expected or not compare_digest(expected.encode(), submitted.encode()):
            abort(400)

    @app.get("/")
    def home():
        return render_template("index.html", form_token=form_token())

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            check_form_token()
            email = request.form.get("email", "").strip()
            password = request.form.get("password", "")

            user = db.get_db().execute(
                "SELECT id, full_name, password_hash, role FROM users WHERE email = ?",
                (email,),
            ).fetchone()

            if user is None or not check_password_hash(user["password_hash"], password):
                return render_template(
                    "login.html",
                    form_token=form_token(),
                    error="Invalid email address or password.",
                ), 401

            session.clear()
            session["user_id"] = user["id"]
            session["full_name"] = user["full_name"]
            session["role"] = user["role"]
            return redirect(url_for("home"))

        return render_template("login.html", form_token=form_token())

    @app.post("/logout")
    def logout():
        check_form_token()
        session.clear()
        return redirect(url_for("home"))

    @app.route("/lab", methods=["GET", "POST"])
    def lab_dashboard():
        if "user_id" not in session:
            return redirect(url_for("login"))

        if session.get("role") != "lab":
            abort(403)

        database = db.get_db()
        patients = database.execute(
            "SELECT id, full_name, email FROM users WHERE role = ? ORDER BY full_name",
            ("patient",),
        ).fetchall()

        error = None
        if request.method == "POST":
            check_form_token()
            patient_id = request.form.get("patient_id", type=int)
            test_type = request.form.get("test_type", "")
            test_name = request.form.get("test_name", "").strip()
            date_performed = request.form.get("date_performed", "")

            if patient_id not in {patient["id"] for patient in patients}:
                error = "Choose a patient from the list."
            elif test_type not in {"blood", "imaging"} or not test_name:
                error = "Choose a test type and enter the test name."
            else:
                try:
                    date_performed = date.fromisoformat(date_performed).isoformat()
                except ValueError:
                    error = "Enter a valid test date."

            if error is None:
                with database:
                    database.execute(
                        """
                        INSERT INTO tests (
                            patient_id, test_type, test_name, date_performed, created_by
                        )
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (patient_id, test_type, test_name, date_performed, session["user_id"]),
                    )
                return redirect(url_for("lab_dashboard"))

        tests = database.execute(
            """
            SELECT tests.id, tests.test_name, tests.date_performed, tests.status,
                   users.full_name AS patient_name
            FROM tests
            JOIN users ON users.id = tests.patient_id
            ORDER BY tests.id DESC
            """
        ).fetchall()

        return render_template(
            "lab.html",
            patients=patients,
            tests=tests,
            form_token=form_token(),
            error=error,
        )

    @app.route("/lab/tests/<int:test_id>/report", methods=["GET", "POST"])
    def edit_report(test_id):
        if "user_id" not in session:
            return redirect(url_for("login"))

        if session.get("role") != "lab":
            abort(403)

        database = db.get_db()
        test = database.execute(
            """
            SELECT id, test_name, test_type, result_text, status
            FROM tests
            WHERE id = ?
            """,
            (test_id,),
        ).fetchone()

        if test is None:
            abort(404)

        if request.method == "POST":
            check_form_token()
            result_text = request.form.get("result_text", "").strip()

            with database:
                database.execute(
                    """
                    UPDATE tests
                    SET result_text = ?,
                        status = CASE
                            WHEN ? <> '' AND (
                                test_type = 'blood' OR (
                                    test_type = 'imaging' AND EXISTS (
                                        SELECT 1 FROM test_images
                                        WHERE test_images.test_id = tests.id
                                    )
                                )
                            ) THEN 'complete'
                            ELSE 'pending'
                        END
                    WHERE id = ? AND status IN ('pending', 'complete')
                    """,
                    (result_text, result_text, test_id),
                )

            return redirect(url_for("lab_dashboard"))

        return render_template(
            "edit_report.html",
            test=test,
            form_token=form_token(),
        )

    return app


app = create_app()

if __name__ == "__main__":
    app.run()