import re


SUPPORTED_LANGUAGES = ("en", "ar")
LANGUAGE_NAMES = {
    "en": "English",
    "ar": "Arabic",
}
OPTION_KEYS = {
    "en": ("A", "B", "C", "D"),
    "ar": ("ا", "ب", "ج", "د"),
}

CURRICULUM_NAMES = {
    "English - Scientific Baccalaureate": "اللغة الإنجليزية - البكالوريا العلمي",
    "Social Studies - Grade 9": "الدراسات الاجتماعية - الصف التاسع",
    "Life Choices": "خيارات الحياة",
    "Success": "النجاح",
    "Medicine": "الطب",
    "Engineering": "الهندسة",
    "Civil Rights": "الحقوق المدنية",
    "United Nations": "الأمم المتحدة",
    "Microorganisms": "الكائنات الحية الدقيقة",
    "Facts about the Human Body": "حقائق عن جسم الإنسان",
    "Citizenship": "المواطنة",
    "Culture Shock": "الصدمة الثقافية",
    "Artificial Intelligence": "الذكاء الاصطناعي",
    "Digital Literacy": "المهارات الرقمية",
    "Final Exam Practice and Answer Analysis":
        "التدريب على الامتحان النهائي وتحليل الإجابات",
    "Syrian Scientific Baccalaureate English curriculum for 2025-2026.":
        "منهاج اللغة الإنجليزية للبكالوريا العلمي السوري للعام 2025-2026.",
    "Syrian Grade 9 History and Geography curriculum for 2025-2026.":
        "منهاج التاريخ والجغرافيا السوري للصف التاسع للعام 2025-2026.",
    "Careers, life decisions, advice, and tense revision.":
        "المهن وقرارات الحياة والنصيحة ومراجعة الأزمنة.",
    "Goals, achievement, experience writing, and success idioms.":
        "الأهداف والإنجاز وكتابة الخبرات وتعبيرات النجاح.",
    "Medicine, healthcare in Syria, and the passive voice.":
        "الطب والرعاية الصحية في سورية والمبني للمجهول.",
    "Engineering history, engineering roles, and causative structures.":
        "تاريخ الهندسة وأدوار المهندسين وتراكيب السببية.",
    "Rights, duties, law vocabulary, and relative clauses.":
        "الحقوق والواجبات ومفردات القانون وجمل الوصل.",
    "The United Nations, school rights and duties, and future forms.":
        "الأمم المتحدة وحقوق المدرسة وواجباتها وصيغ المستقبل.",
    "Viruses, bacteria, environmental health, and conditionals.":
        "الفيروسات والبكتيريا والصحة البيئية والجمل الشرطية.",
    "Body systems, wishes, and asking for help.":
        "أجهزة الجسم والتمنيات وطلب المساعدة.",
    "Citizenship, paired conjunctions, and offers.":
        "المواطنة وأدوات الربط المزدوجة والعروض.",
    "Cultural adaptation, email writing, and modal verbs.":
        "التكيف الثقافي وكتابة البريد الإلكتروني والأفعال الناقصة.",
    "Uses of AI, technology vocabulary, and reported speech.":
        "استخدامات الذكاء الاصطناعي ومفردات التقنية والكلام المنقول.",
    "E-government, online learning, inversion, and permission.":
        "الحكومة الإلكترونية والتعلم عبر الإنترنت والقلب النحوي والاستئذان.",
    "Practice with the 2025 examination and its marking scheme.":
        "التدريب على امتحان 2025 وسلم تصحيحه.",
    "History: Syria from the First World War to the present.":
        "التاريخ: سورية منذ الحرب العالمية الأولى حتى الوقت الحاضر.",
    "History: Lebanon, Jordan, and Palestine from the First World War to the present.":
        "التاريخ: لبنان والأردن وفلسطين منذ الحرب العالمية الأولى حتى الوقت الحاضر.",
    "History: Iraq and the Arabian Peninsula in modern history.":
        "التاريخ: العراق وشبه الجزيرة العربية في التاريخ الحديث.",
    "History: The Nile Valley and Horn of Africa in modern history.":
        "التاريخ: وادي النيل والقرن الإفريقي في التاريخ الحديث.",
    "History: The Arab Maghreb states in modern history.":
        "التاريخ: دول المغرب العربي في التاريخ الحديث.",
    "Geography: The Arab world, its regions, and Syria's geographical importance.":
        "الجغرافيا: الوطن العربي وأقاليمه وأهمية موقع سورية الجغرافي.",
    "Geography: Natural resources and environments in the Arab world and Syria.":
        "الجغرافيا: الموارد الطبيعية والبيئات في الوطن العربي وسورية.",
    "Geography: Human resources and patterns of living in the Arab world and Syria.":
        "الجغرافيا: الموارد البشرية وأنماط المعيشة في الوطن العربي وسورية.",
    "Geography: Agriculture, energy, minerals, and other primary economic activities.":
        "الجغرافيا: الزراعة والطاقة والمعادن والأنشطة الاقتصادية الأولية الأخرى.",
    "Geography: Industry, transport, trade, tourism, and service activities.":
        "الجغرافيا: الصناعة والنقل والتجارة والسياحة والأنشطة الخدمية.",
    "Cumulative Social Studies practice and comprehensive examination models.":
        "تدريبات تراكمية في الاجتماعيات ونماذج امتحانية شاملة.",
    "Syria from World War I to the Present":
        "سورية منذ الحرب العالمية الأولى حتى الوقت الحاضر",
    "Lebanon, Jordan, and Palestine from World War I to the Present":
        "لبنان والأردن وفلسطين منذ الحرب العالمية الأولى حتى الوقت الحاضر",
    "Iraq and the Arabian Peninsula from World War I to the Present":
        "العراق وشبه الجزيرة العربية منذ الحرب العالمية الأولى حتى الوقت الحاضر",
    "The Nile Valley and Horn of Africa from World War I to the Present":
        "وادي النيل والقرن الإفريقي منذ الحرب العالمية الأولى حتى الوقت الحاضر",
    "Arab Maghreb Union Countries from World War I to the Present":
        "دول اتحاد المغرب العربي منذ الحرب العالمية الأولى حتى الوقت الحاضر",
    "The Arab World: Location, Regions, and Syria's Place Within It":
        "الوطن العربي: موقعه وأقاليمه ومكانة سورية فيه",
    "Natural Resources and Environments in the Arab World and Syria":
        "الموارد الطبيعية والبيئات في الوطن العربي وسورية",
    "Human Resources in the Arab World and Syria":
        "الموارد البشرية في الوطن العربي وسورية",
    "Primary Economic Activities in the Arab World and Syria":
        "الأنشطة الاقتصادية الأولية في الوطن العربي وسورية",
    "Secondary and Tertiary Economic Activities in the Arab World and Syria":
        "الأنشطة الاقتصادية الثانوية والثالثية في الوطن العربي وسورية",
    "Comprehensive Review and Exam Models": "المراجعة الشاملة ونماذج الامتحان",
}
CURRICULUM_NAMES_TO_ENGLISH = {
    arabic: english for english, arabic in CURRICULUM_NAMES.items()
}


def normalize_language(value):
    return value if value in SUPPORTED_LANGUAGES else "en"


def language_name(value):
    return LANGUAGE_NAMES[normalize_language(value)]


def option_keys(value):
    return OPTION_KEYS[normalize_language(value)]


def localize_curriculum_name(value, language):
    text = str(value or "")
    if normalize_language(language) == "ar":
        return CURRICULUM_NAMES.get(text, text)
    return CURRICULUM_NAMES_TO_ENGLISH.get(text, text)


def arabic_character_ratio(value):
    letters = re.findall(r"[^\W\d_]", str(value or ""), flags=re.UNICODE)
    if not letters:
        return 0
    arabic_letters = re.findall(r"[\u0600-\u06ff]", "".join(letters))
    return len(arabic_letters) / len(letters)


def text_matches_language(value, language):
    text = str(value or "").strip()
    if not text:
        return False
    ratio = arabic_character_ratio(text)
    if normalize_language(language) == "ar":
        return ratio >= 0.2
    return ratio < 0.2


def localized_text(language, english, arabic):
    return arabic if normalize_language(language) == "ar" else english
