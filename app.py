from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


app = Flask(__name__)

app.secret_key = "habit-secret-key"

DATABASE = "storage/db.sqlite"


# --------------------------------------------------
# Database Connection
# --------------------------------------------------

def get_db():

    conn = sqlite3.connect(DATABASE)

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")

    return conn



# --------------------------------------------------
# Database Initialization
# --------------------------------------------------

def init_db():

    os.makedirs("storage", exist_ok=True)

    conn = get_db()

    conn.executescript("""

    CREATE TABLE IF NOT EXISTS habits (

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        name TEXT NOT NULL,

        description TEXT,

        frequency TEXT DEFAULT 'daily',

        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

    );


    CREATE TABLE IF NOT EXISTS checkins (

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        habit_id INTEGER NOT NULL,

        checkin_date DATE NOT NULL,

        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,


        FOREIGN KEY(habit_id)

        REFERENCES habits(id)

        ON DELETE CASCADE,


        UNIQUE(habit_id, checkin_date)

    );


    CREATE INDEX IF NOT EXISTS idx_checkins_habit

    ON checkins(habit_id);


    CREATE INDEX IF NOT EXISTS idx_checkins_date

    ON checkins(checkin_date);


    """)


    conn.close()



# --------------------------------------------------
# Timezone Helper
# --------------------------------------------------

def today_date():

    return datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).date()



# --------------------------------------------------
# Streak Functions
# --------------------------------------------------

def get_checkin_dates(habit_id):

    conn = get_db()

    rows = conn.execute(

        """
        SELECT checkin_date
        FROM checkins
        WHERE habit_id = ?
        ORDER BY checkin_date
        """,

        (habit_id,)

    ).fetchall()


    conn.close()


    return [

        datetime.strptime(
            row["checkin_date"],
            "%Y-%m-%d"
        ).date()

        for row in rows

    ]



def calculate_current_streak(dates):

    if not dates:

        return 0


    date_set = set(dates)


    current = today_date()


    streak = 0


    while current in date_set:

        streak += 1

        current -= timedelta(days=1)


    return streak



def calculate_longest_streak(dates):

    if not dates:

        return 0


    dates = sorted(dates)


    longest = 1

    current = 1


    for i in range(1, len(dates)):


        difference = (
            dates[i] - dates[i-1]
        ).days


        if difference == 1:

            current += 1


        else:

            current = 1



        longest = max(
            longest,
            current
        )


    return longest



# --------------------------------------------------
# Home Page
# --------------------------------------------------

@app.route("/")
def home():


    conn = get_db()


    habits = conn.execute(

        """
        SELECT *
        FROM habits
        ORDER BY created_at DESC
        """

    ).fetchall()


    conn.close()


    habit_data = []


    for habit in habits:


        dates = get_checkin_dates(
            habit["id"]
        )


        habit_data.append({

            "habit": habit,

            "current_streak":
                calculate_current_streak(dates),

            "longest_streak":
                calculate_longest_streak(dates),

            "completed_today":
                today_date() in dates

        })



    return render_template(

        "home.html",

        habits=habit_data

    )



# --------------------------------------------------
# Create Habit
# --------------------------------------------------

@app.route("/habits/new", methods=["GET", "POST"])
def create_habit():


    if request.method == "POST":


        name = request.form["name"].strip()

        description = request.form.get(
            "description"
        )


        frequency = request.form.get(
            "frequency",
            "daily"
        )


        if not name:

            flash(
                "Habit name is required",
                "danger"
            )

            return redirect(
                url_for("create_habit")
            )



        conn = get_db()


        conn.execute(

            """
            INSERT INTO habits
            (name, description, frequency)

            VALUES (?, ?, ?)

            """,

            (
                name,
                description,
                frequency
            )

        )


        conn.commit()

        conn.close()


        flash(
            "Habit created",
            "success"
        )


        return redirect(
            url_for("home")
        )



    return render_template(

        "create_update.html",

        title="Create Habit",

        habit=None

    )



# --------------------------------------------------
# Edit Habit
# --------------------------------------------------

@app.route("/habits/<int:id>/edit",
           methods=["GET", "POST"])
def edit_habit(id):


    conn = get_db()


    habit = conn.execute(

        """
        SELECT *
        FROM habits
        WHERE id=?

        """,

        (id,)

    ).fetchone()



    if not habit:

        return "Habit not found"



    if request.method == "POST":


        name = request.form["name"].strip()

        description = request.form.get(
            "description"
        )


        frequency = request.form.get(
            "frequency"
        )


        if not name:

            flash(
                "Name cannot be empty",
                "danger"
            )

            return redirect(
                url_for(
                    "edit_habit",
                    id=id
                )
            )


        conn.execute(

            """
            UPDATE habits

            SET name=?,
                description=?,
                frequency=?

            WHERE id=?

            """,

            (
                name,
                description,
                frequency,
                id
            )

        )


        conn.commit()

        conn.close()


        flash(
            "Habit updated",
            "success"
        )


        return redirect(
            url_for("home")
        )



    conn.close()


    return render_template(

        "create_update.html",

        title="Edit Habit",

        habit=habit

    )



# --------------------------------------------------
# Habit Detail
# --------------------------------------------------

@app.route("/habits/<int:id>")
def detail(id):


    conn = get_db()


    habit = conn.execute(

        """
        SELECT *
        FROM habits
        WHERE id=?

        """,

        (id,)

    ).fetchone()



    checkins = conn.execute(

        """
        SELECT checkin_date

        FROM checkins

        WHERE habit_id=?

        ORDER BY checkin_date DESC

        """,

        (id,)

    ).fetchall()


    conn.close()


    dates = [

        row["checkin_date"]

        for row in checkins

    ]



    return render_template(

        "detail.html",

        habit=habit,

        checkins=dates,

        current_streak=
            calculate_current_streak(
                [
                    datetime.strptime(
                        d,
                        "%Y-%m-%d"
                    ).date()

                    for d in dates
                ]
            ),

        longest_streak=
            calculate_longest_streak(
                [
                    datetime.strptime(
                        d,
                        "%Y-%m-%d"
                    ).date()

                    for d in dates
                ]
            )

    )



# --------------------------------------------------
# Delete Habit
# --------------------------------------------------

@app.route("/habits/<int:id>/delete",
           methods=["POST"])
def delete_habit(id):


    conn = get_db()


    conn.execute(

        """
        DELETE FROM habits
        WHERE id=?

        """,

        (id,)

    )


    conn.commit()

    conn.close()


    flash(
        "Habit deleted",
        "success"
    )


    return redirect(
        url_for("home")
    )



# --------------------------------------------------
# Check-in
# --------------------------------------------------

@app.route("/habits/<int:id>/checkin",
           methods=["POST"])
def checkin(id):


    conn = get_db()


    try:


        conn.execute(

            """
            INSERT INTO checkins

            (habit_id, checkin_date)

            VALUES (?,?)

            """,

            (
                id,
                str(today_date())
            )

        )


        conn.commit()


        flash(
            "Marked complete",
            "success"
        )


    except sqlite3.IntegrityError:


        flash(
            "Already completed today",
            "warning"
        )



    conn.close()


    return redirect(
        url_for("home")
    )



# --------------------------------------------------
# Start Application
# --------------------------------------------------

if __name__ == "__main__":

    init_db()

    app.run(
        debug=True
    )