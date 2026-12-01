"""The built-in task library.

Behavioral Activation encourages small, concrete activities across several
areas of life. The nine categories below are a simplified version of the
"life areas" used in the revised Brief Behavioral Activation Treatment for
Depression (BATD-R; Lejuez et al., 2011).

Every task is described by:
    name             a short, concrete action that is easy to start
    category         one of the keys in CATEGORIES
    difficulty       1 = easy to start, 2 = needs some effort, 3 = demanding
    energy_required  1 = low, 2 = moderate, 3 = high
    social_level     1 = alone, 2 = light contact (a message, a short chat), 3 = in person or a call
    duration_min     rough time needed, in minutes
    activity_type    "pleasure" (mainly enjoyable), "mastery" (gives a sense of
                     accomplishment) or "both"

The task texts were written for this prototype, guided by Behavioral Activation
principles, and the ratings are the author's own estimates. Neither has been
validated with users yet.
Users can add their own tasks in the app; those are stored in the database.
"""

CATEGORIES = {
    "movement": {
        "label": "Physical Activity",
        "description": "Moving the body, from a short walk to a full workout.",
    },
    "selfcare": {
        "label": "Self-Care & Routine",
        "description": "Sleep, food, hygiene and the small routines that keep a day stable.",
    },
    "environment": {
        "label": "Home & Environment",
        "description": "Small actions that make your space easier to live and work in.",
    },
    "social": {
        "label": "Social Connection",
        "description": "Reaching out to, spending time with, and staying in touch with people.",
    },
    "learning": {
        "label": "Study & Work",
        "description": "Progress on courses, projects and responsibilities, in small steps.",
    },
    "creative": {
        "label": "Hobbies & Creativity",
        "description": "Activities done mainly because they are enjoyable.",
    },
    "mindfulness": {
        "label": "Mind & Emotions",
        "description": "Reflection, calming and coping skills.",
    },
    "nature": {
        "label": "Nature & Outdoors",
        "description": "Daylight, fresh air and green spaces.",
    },
    "values": {
        "label": "Values & Contribution",
        "description": "Kindness, helping others and steps toward what matters to you.",
    },
}

# (name, category, difficulty, energy_required, social_level, duration_min, activity_type)
TASKS = [
    # --- Physical Activity -------------------------------------------------
    ("Walk outside for 10 minutes", "movement", 1, 1, 1, 10, "both"),
    ("Do a 5-minute stretching routine", "movement", 1, 1, 1, 5, "mastery"),
    ("Dance to two of your favourite songs", "movement", 1, 2, 1, 8, "pleasure"),
    ("Take the stairs instead of the elevator today", "movement", 1, 2, 1, 5, "mastery"),
    ("Do a 15-minute home workout", "movement", 2, 2, 1, 15, "mastery"),
    ("Go for a 20-minute bike ride", "movement", 2, 3, 1, 20, "both"),
    ("Go for a 30-minute brisk walk or jog", "movement", 2, 3, 1, 30, "mastery"),
    ("Join a group exercise class or sport", "movement", 3, 3, 3, 60, "both"),

    # --- Self-Care & Routine ----------------------------------------------
    ("Drink a full glass of water", "selfcare", 1, 1, 1, 1, "mastery"),
    ("Take a shower and change into fresh clothes", "selfcare", 1, 1, 1, 15, "mastery"),
    ("Eat a proper meal sitting down", "selfcare", 1, 1, 1, 20, "both"),
    ("Start winding down 30 minutes before bed", "selfcare", 1, 1, 1, 30, "mastery"),
    ("Lay out tomorrow's clothes and bag tonight", "selfcare", 1, 1, 1, 10, "mastery"),
    ("Get up at your planned wake-up time", "selfcare", 2, 1, 1, 1, "mastery"),
    ("Cook a simple healthy meal from scratch", "selfcare", 2, 2, 1, 40, "both"),
    ("Book an appointment you have been putting off", "selfcare", 2, 1, 2, 10, "mastery"),

    # --- Home & Environment -----------------------------------------------
    ("Open the windows and let fresh air in", "environment", 1, 1, 1, 2, "pleasure"),
    ("Make your bed", "environment", 1, 1, 1, 3, "mastery"),
    ("Clear one surface, like your desk or nightstand", "environment", 1, 1, 1, 5, "mastery"),
    ("Take out the trash and recycling", "environment", 1, 1, 1, 5, "mastery"),
    ("Wash the dishes", "environment", 1, 1, 1, 15, "mastery"),
    ("Do one load of laundry", "environment", 1, 2, 1, 30, "mastery"),
    ("Reorganize one drawer or shelf", "environment", 2, 2, 1, 20, "mastery"),
    ("Deep-clean one room", "environment", 3, 3, 1, 60, "mastery"),

    # --- Social Connection ------------------------------------------------
    ("Send a friend something that made you think of them", "social", 1, 1, 2, 2, "pleasure"),
    ("Reply to a message you have been putting off", "social", 1, 1, 2, 5, "mastery"),
    ("Text someone you have not talked to in a while", "social", 1, 1, 2, 5, "both"),
    ("Make small talk with a classmate, coworker or shopkeeper", "social", 2, 1, 2, 5, "mastery"),
    ("Make a plan to meet someone this week", "social", 2, 1, 2, 10, "both"),
    ("Call a friend or family member", "social", 2, 1, 3, 15, "both"),
    ("Have a meal or coffee with someone", "social", 2, 2, 3, 45, "pleasure"),
    ("Go to a club, meetup or community event", "social", 3, 3, 3, 90, "both"),

    # --- Study & Work -----------------------------------------------------
    ("Write a short to-do list for tomorrow", "learning", 1, 1, 1, 5, "mastery"),
    ("Open your project and do one small step", "learning", 1, 1, 1, 10, "mastery"),
    ("Review your notes for 15 minutes", "learning", 1, 2, 1, 15, "mastery"),
    ("Answer one important email", "learning", 2, 1, 2, 15, "mastery"),
    ("Do one 25-minute focus block on a single task", "learning", 2, 2, 1, 25, "mastery"),
    ("Look up one thing you have been stuck on", "learning", 2, 2, 1, 20, "mastery"),
    ("Ask a classmate, TA or colleague for help with a problem", "learning", 2, 2, 3, 15, "mastery"),
    ("Work 90 minutes on your hardest task", "learning", 3, 3, 1, 90, "mastery"),

    # --- Hobbies & Creativity ---------------------------------------------
    ("Listen to an album you love", "creative", 1, 1, 1, 40, "pleasure"),
    ("Doodle or sketch for 10 minutes", "creative", 1, 1, 1, 10, "pleasure"),
    ("Read a few pages of a book you enjoy", "creative", 1, 1, 1, 15, "pleasure"),
    ("Play a game you enjoy for 20 minutes", "creative", 1, 1, 1, 20, "pleasure"),
    ("Practice an instrument or a song", "creative", 2, 2, 1, 20, "both"),
    ("Start a small creative project (photo, writing, craft)", "creative", 2, 2, 1, 30, "both"),
    ("Cook or bake something new", "creative", 2, 2, 1, 60, "both"),
    ("Share something you made with someone", "creative", 2, 1, 3, 10, "both"),

    # --- Mind & Emotions --------------------------------------------------
    ("Take 10 slow breaths", "mindfulness", 1, 1, 1, 2, "mastery"),
    ("Do 5 minutes of guided meditation", "mindfulness", 1, 1, 1, 5, "mastery"),
    ("Write down three things that went okay today", "mindfulness", 1, 1, 1, 5, "both"),
    ("Free-write for 5 minutes, no rules", "mindfulness", 1, 1, 1, 5, "mastery"),
    ("Spend 15 minutes away from screens", "mindfulness", 1, 1, 1, 15, "pleasure"),
    ("Plan one enjoyable activity for this week", "mindfulness", 1, 1, 1, 5, "both"),
    ("Write down one worry and one small next step", "mindfulness", 2, 1, 1, 10, "mastery"),
    ("Notice and reframe one unhelpful thought", "mindfulness", 2, 2, 1, 10, "mastery"),

    # --- Nature & Outdoors ------------------------------------------------
    ("Sit outside or by a window in daylight for 10 minutes", "nature", 1, 1, 1, 10, "pleasure"),
    ("Water or care for a plant", "nature", 1, 1, 1, 5, "both"),
    ("Watch the sunrise or sunset", "nature", 1, 1, 1, 15, "pleasure"),
    ("Walk through a park or green space", "nature", 1, 2, 1, 30, "pleasure"),
    ("Photograph five interesting things outdoors", "nature", 1, 2, 1, 20, "pleasure"),
    ("Have a picnic or eat outdoors", "nature", 2, 2, 2, 45, "pleasure"),
    ("Go for a hike or a longer nature walk", "nature", 3, 3, 1, 90, "both"),
    ("Visit a new outdoor spot with a friend", "nature", 3, 3, 3, 90, "both"),

    # --- Values & Contribution --------------------------------------------
    ("Write down what matters most to you this month", "values", 1, 1, 1, 10, "mastery"),
    ("Thank someone for something they did", "values", 1, 1, 2, 5, "both"),
    ("Do one small kind thing for someone", "values", 1, 1, 2, 5, "both"),
    ("Help a family member or roommate with a chore", "values", 1, 2, 2, 20, "both"),
    ("Take one step toward a long-term goal", "values", 2, 2, 1, 20, "mastery"),
    ("Donate or give away items you no longer need", "values", 2, 2, 1, 30, "mastery"),
    ("Teach or explain something you know to someone", "values", 2, 2, 3, 20, "both"),
    ("Volunteer for a local cause", "values", 3, 3, 3, 120, "both"),
]

ACTIVITY_TYPES = ("pleasure", "mastery", "both")


def category_label(key: str) -> str:
    """Readable name for a category key, e.g. "movement" -> "Physical Activity"."""
    meta = CATEGORIES.get(key)
    return meta["label"] if meta else str(key).title()
