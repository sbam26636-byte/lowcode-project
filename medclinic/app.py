from datetime import date
from io import BytesIO
from pathlib import Path
from secrets import compare_digest, token_hex

from flask import (
    Flask,
    abort,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from PIL import Image, UnidentifiedImageError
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
        if "form_token" not in session:
            session["form_token"] = token_hex(32)
        return session["form_token"]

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

        images = database.execute(
            """
            SELECT id, original_filename
            FROM test_images
            WHERE test_id = ?
            ORDER BY id
            """,
            (test_id,),
        ).fetchall()

        return render_template(
            "edit_report.html",
            test=test,
            form_token=form_token(),
            images=images,
        )

    @app.post("/lab/tests/<int:test_id>/release")
    def release_test(test_id):
        if "user_id" not in session:
            return redirect(url_for("login"))

        if session.get("role") != "lab":
            abort(403)

        check_form_token()
        database = db.get_db()

        with database:
            updated = database.execute(
                """
                UPDATE tests
                SET status = 'available', available_at = CURRENT_TIMESTAMP
                WHERE id = ?
                  AND status = 'complete'
                  AND TRIM(COALESCE(result_text, '')) <> ''
                  AND (
                      test_type = 'blood' OR (
                          test_type = 'imaging' AND EXISTS (
                              SELECT 1 FROM test_images
                              WHERE test_images.test_id = tests.id
                          )
                      )
                  )
                """,
                (test_id,),
            )

            if updated.rowcount == 0:
                test = database.execute(
                    "SELECT status FROM tests WHERE id = ?",
                    (test_id,),
                ).fetchone()

                if test is None:
                    abort(404)

                if test["status"] != "available":
                    abort(409, description="Only complete tests can be marked as available.")

        return redirect(url_for("edit_report", test_id=test_id))

    @app.get("/lab/test-images/<int:image_id>")
    def view_test_image(image_id):
        if "user_id" not in session:
            return redirect(url_for("login"))

        if session.get("role") != "lab":
            abort(403)

        image = db.get_db().execute(
            "SELECT file_path FROM test_images WHERE id = ?",
            (image_id,),
        ).fetchone()

        if image is None:
            abort(404)

        return send_from_directory(
            Path(app.instance_path) / "test_images",
            image["file_path"],
        )

    @app.post("/lab/tests/<int:test_id>/image")
    def upload_test_image(test_id):
        if "user_id" not in session:
            return redirect(url_for("login"))

        if session.get("role") != "lab":
            abort(403)

        check_form_token()

        database = db.get_db()
        test = database.execute(
            "SELECT test_type, status FROM tests WHERE id = ?",
            (test_id,),
        ).fetchone()

        if test is None:
            abort(404)

        if test["test_type"] != "imaging" or test["status"] not in {"pending", "complete"}:
            abort(409, description="This exam cannot accept an image.")

        upload = request.files.get("image")
        if upload is None or not upload.filename:
            abort(400, description="Choose a PNG or JPEG image.")

        max_size = 5 * 1024 * 1024
        contents = upload.stream.read(max_size + 1)
        if len(contents) > max_size:
            abort(413, description="The image must be 5 MB or smaller.")

        try:
            with Image.open(BytesIO(contents), formats=["PNG", "JPEG"]) as image:
                extension = {"PNG": ".png", "JPEG": ".jpg"}[image.format]
                image.verify()
        except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError):
            abort(400, description="Choose a valid PNG or JPEG image.")

        image_folder = Path(app.instance_path) / "test_images"
        image_folder.mkdir(parents=True, exist_ok=True)
        image_path = image_folder / f"{token_hex(16)}{extension}"

        try:
            with database:
                updated = database.execute(
                    """
                    UPDATE tests
                    SET status = CASE
                        WHEN TRIM(COALESCE(result_text, '')) <> '' THEN 'complete'
                        ELSE 'pending'
                    END
                    WHERE id = ? AND test_type = 'imaging'
                      AND status IN ('pending', 'complete')
                    """,
                    (test_id,),
                )
                if updated.rowcount != 1:
                    abort(409, description="This exam cannot accept an image.")

                image_path.write_bytes(contents)
                database.execute(
                    """
                    INSERT INTO test_images (test_id, file_path, original_filename)
                    VALUES (?, ?, ?)
                    """,
                    (test_id, image_path.name, upload.filename),
                )
        except Exception:
            image_path.unlink(missing_ok=True)
            raise

        return redirect(url_for("edit_report", test_id=test_id))

    return app


app = create_app()

if __name__ == "__main__":
    app.run()