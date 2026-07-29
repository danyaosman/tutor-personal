import { Link } from "@tanstack/react-router";
import { useQueryClient } from "@tanstack/react-query";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

export type EduLang = "en" | "ar";

type LanguageToggleProps = {
  lang: EduLang;
  setLang: (lang: EduLang) => void;
};

type EduFooterProps = {
  lang: EduLang;
};

type EduLanguageContextValue = {
  lang: EduLang;
  setLang: (lang: EduLang) => void;
  dir: "ltr" | "rtl";
  isArabic: boolean;
};

const EduLanguageContext = createContext<EduLanguageContextValue | null>(null);

const textNodeOriginals = new WeakMap<Text, string>();
const elementOriginals = new WeakMap<HTMLElement, Record<string, string>>();

const translations: Record<string, string> = {
  "Choose role": "اختيار الدور",
  Login: "تسجيل الدخول",
  "Get Started": "ابدأ الآن",
  "AI Tutor - Digital Twin Learning": "مدرس ذكي - تعلم بتوأم رقمي",
  "Learn from a teacher's": "تعلم من أسلوب",
  "Digital Twin": "التوأم الرقمي",
  "EduMind helps teachers turn course resources and teaching style into an AI learning experience. Students can ask questions, take quizzes, and review the topics they need to improve.":
    "تساعد EduMind المدرسين على تحويل مصادر الكورس وأسلوب الشرح إلى تجربة تعليمية ذكية. يستطيع الطلاب طرح الأسئلة، حل الاختبارات، ومراجعة المواضيع التي يحتاجون إلى تحسينها.",
  "Join as Teacher": "انضم كمدرس",
  "Join as Student": "انضم كطالب",
  "Digital Twin Ready": "التوأم الرقمي جاهز",
  "Upload PDF": "رفع ملف PDF",
  "Add teaching style": "إضافة أسلوب الشرح",
  "AI Tutor teaches": "المدرس الذكي يشرح",
  "Weak topics appear": "ظهور نقاط الضعف",
  "How it works": "كيف تعمل المنصة؟",
  "One course becomes a personalized AI learning space": "كورس واحد يتحول إلى مساحة تعليمية شخصية",
  "Teacher creates a course": "المدرس ينشئ الكورس",
  "Course information, grade, description, goals, and resources stay connected to the backend.":
    "تبقى معلومات الكورس، المرحلة، الوصف، الأهداف، والمصادر مرتبطة بالباكند.",
  "Uploads resources": "يرفع المصادر",
  "PDF files become searchable course knowledge for student questions.":
    "تتحول ملفات PDF إلى معرفة قابلة للبحث لأسئلة الطلاب.",
  "Digital Twin teaches": "التوأم الرقمي يشرح",
  "The AI answers using course material and teacher guidance.":
    "يجيب الذكاء الاصطناعي اعتماداً على مادة الكورس وتوجيهات المدرس.",
  "Practice finds gaps": "التدريب يكشف الفجوات",
  "Quizzes, flashcards, and progress views help students review weak topics.":
    "تساعد الاختبارات والبطاقات وصفحات التقدم الطلاب على مراجعة المواضيع الضعيفة.",
  Teacher: "مدرس",
  Student: "طالب",
  "Build your teaching twin": "ابن توأمك التعليمي",
  "Create courses, upload PDFs, add teaching instructions, and follow student progress.":
    "أنشئ الكورسات، ارفع ملفات PDF، أضف تعليمات الشرح، وتابع تقدم الطلاب.",
  "Learn with AI support": "تعلم بدعم ذكي",
  "Join courses, ask the AI Tutor questions, take quizzes, and improve weak topics.":
    "انضم للكورسات، اسأل المدرس الذكي، حل الاختبارات، وحسن نقاط ضعفك.",
  Platform: "المنصة",
  Home: "الرئيسية",
  Workspaces: "المسارات",
  "Teacher space": "مساحة المدرس",
  "Student space": "مساحة الطالب",
  System: "النظام",
  "Smart learning interface project": "مشروع واجهة تعليمية ذكية",
  Courses: "الكورسات",
  Subjects: "المواد",
  Syllabus: "الخطة",
  Analytics: "التحليلات",
  Settings: "الإعدادات",
  Quizzes: "الاختبارات",
  Flashcards: "البطاقات",
  Progress: "التقدم",
  Logout: "تسجيل الخروج",
  "Create account": "إنشاء حساب",
  EduMind: "EduMind",
  "Welcome back": "مرحباً بعودتك",
  "Sign in to continue building your AI teaching twin.": "سجل الدخول لمتابعة استخدام منصتك التعليمية الذكية.",
  Username: "اسم المستخدم",
  Password: "كلمة المرور",
  "Sign In": "تسجيل الدخول",
  "Signing in...": "جاري تسجيل الدخول...",
  "Enter your password": "أدخل كلمة المرور",
  "Unable to sign in.": "تعذر تسجيل الدخول. تحقق من البيانات وحاول مرة أخرى.",
  "Your session has expired. Please sign in again.":
    "انتهت صلاحية جلستك. يرجى تسجيل الدخول مرة أخرى.",
  "Create one": "أنشئ حساباً",
  "Don't have an account?": "ليس لديك حساب؟",
  "Create your account": "إنشاء حساب",
  "Start learning or training your AI teaching twin in minutes.": "ابدأ التعلم أو تدريب التوأم التعليمي خلال دقائق.",
  "Teacher account": "حساب المدرس",
  "Student account": "حساب الطالب",
  "Build your teaching twin.": "ابن توأمك التعليمي.",
  "Start learning smarter.": "ابدأ تعلماً أذكى.",
  "Create courses, upload PDFs, add teaching instructions, and follow student progress from one clean dashboard.":
    "أنشئ الكورسات، ارفع ملفات PDF، أضف تعليمات الشرح، وتابع تقدم الطلاب من لوحة واحدة.",
  "Join courses, chat with your teacher's Digital Twin, take quizzes, and understand your weak topics faster.":
    "انضم للكورسات، تحدث مع التوأم الرقمي للمدرس، حل الاختبارات، وافهم نقاط ضعفك بسرعة.",
  "I am a Teacher": "أنا مدرس",
  "I am a Student": "أنا طالب",
  "First name": "الاسم الأول",
  "First Name": "الاسم الأول",
  "Last name": "اسم العائلة",
  "Last Name": "اسم العائلة",
  Email: "البريد الإلكتروني",
  Phone: "الهاتف",
  "I am a": "أنا",
  "Grade Level": "المرحلة الدراسية",
  "Create Account": "إنشاء الحساب",
  "Creating account...": "جاري إنشاء الحساب...",
  "Already have an account?": "لديك حساب بالفعل؟",
  "Sign in": "تسجيل الدخول",
  "Choose your workspace": "اختر مساحة العمل",
  "How will you use EduMind?": "كيف ستستخدم EduMind؟",
  "Choose the backend-supported role for the demo flow: teacher or student.":
    "اختر الدور المدعوم في الباكند لمسار العرض: مدرس أو طالب.",
  "Build courses and Digital Twins": "ابن الكورسات والتوائم الرقمية",
  "Create courses, upload PDFs, tune teaching guidance, and inspect student progress.":
    "أنشئ الكورسات، ارفع ملفات PDF، اضبط توجيهات الشرح، وتابع تقدم الطلاب.",
  "Create teacher account": "إنشاء حساب مدرس",
  "Create student account": "إنشاء حساب طالب",
  "My Courses": "كورساتي",
  "My Subjects": "موادي",
  "Subject Courses": "كورسات المادة",
  "Showcase every subject here, filter them by grade, and open one to manage its courses.":
    "اعرض جميع المواد، وصفّها حسب المرحلة، وافتح أي مادة لإدارة كورساتها.",
  "Enrolling in a subject gives you access to every active course inside it.":
    "يمنحك التسجيل في المادة إمكانية الوصول إلى كل كورس نشط بداخلها.",
  "Browse your grade subjects": "تصفح مواد مرحلتك",
  "Loading subjects...": "جاري تحميل المواد...",
  "Search your subjects or courses...": "ابحث في موادك أو كورساتك...",
  "Search by subject, teacher, or description...": "ابحث بالمادة أو المدرس أو الوصف...",
  "You are not enrolled in any subjects yet": "لم تسجل في أي مادة بعد",
  "Enrollment includes every active course in this subject.":
    "يشمل التسجيل كل كورس نشط في هذه المادة.",
  "This removes access to every course in this subject.":
    "سيؤدي هذا إلى إزالة الوصول إلى كل كورس في هذه المادة.",
  "No active courses have been added to this subject yet.":
    "لم تتم إضافة كورسات نشطة إلى هذه المادة بعد.",
  "No subjects or courses match your search.": "لا توجد مواد أو كورسات تطابق بحثك.",
  "No subjects yet": "لا توجد مواد بعد",
  "No subjects for this grade": "لا توجد مواد لهذه المرحلة",
  "Filter by grade": "التصفية حسب المرحلة",
  "All grades": "كل المراحل",
  "Search courses": "البحث في الكورسات",
  "Search by course name": "ابحث باسم الكورس",
  "No courses in this subject yet": "لا توجد كورسات في هذه المادة بعد",
  "No matching courses": "لا توجد كورسات مطابقة",
  "Invalid subject": "مادة غير صالحة",
  "The subject link is invalid.": "رابط المادة غير صالح.",
  Name: "الاسم",
  Status: "الحالة",
  "What this subject covers...": "ما الذي تغطيه هذه المادة...",
  "What students will learn in this course...": "ما الذي سيتعلمه الطلاب في هذا الكورس...",
  "e.g. Cell Structure": "مثال: تركيب الخلية",
  "View your enrolled courses or browse active courses from tutors.": "اعرض كورساتك المسجلة أو تصفح الكورسات النشطة من المدرسين.",
  "Create, manage, and organize the courses you teach.": "أنشئ وأدر ونظم الكورسات التي تدرسها.",
  "Update your tutor profile and the guidance used for your teaching twin.":
    "حدّث ملف المدرس والتوجيهات المستخدمة في التوأم التعليمي.",
  "Keep your learner profile current for course recommendations and progress reporting.":
    "حافظ على تحديث ملف الطالب لتوصيات الكورسات وتقارير التقدم.",
  "Take practice quizzes generated from your enrolled course PDFs.":
    "حل اختبارات تدريبية مولدة من ملفات PDF الخاصة بالكورسات المسجلة.",
  "Review flashcards generated from your enrolled course PDFs.":
    "راجع البطاقات التعليمية المولدة من ملفات PDF الخاصة بالكورسات المسجلة.",
  "Track your course activity, quiz performance, flashcards, and AI tutor usage.":
    "تابع نشاط الكورسات، أداء الاختبارات، البطاقات، واستخدام المدرس الذكي.",
  "Shape how the AI tutor explains your course material to learners.":
    "حدد كيف يشرح المدرس الذكي مادة الكورس للطلاب.",
  "Generate and refine course syllabi from your uploaded materials.":
    "ولّد وعدّل خطط الكورسات من المواد المرفوعة.",
  "Understand course performance, learner activity, and weak topic signals.":
    "افهم أداء الكورسات، نشاط الطلاب، وإشارات المواضيع الضعيفة.",
  "Browse Catalog": "تصفح الكتالوج",
  "Generate from a Course": "توليد من كورس",
  "Open Courses": "فتح الكورسات",
  Open: "فتح",
  Close: "إغلاق",
  "View Previous": "عرض السابق",
  Start: "ابدأ",
  Retake: "إعادة",
  "Submit Quiz": "تسليم الاختبار",
  Previous: "السابق",
  Next: "التالي",
  "Save Settings": "حفظ الإعدادات",
  "Saving...": "جاري الحفظ...",
  "Profile saved.": "تم حفظ الملف الشخصي.",
  "Tutor Profile": "ملف المدرس",
  "Learner Profile": "ملف الطالب",
  "Teaching Style Summary": "ملخص أسلوب الشرح",
  "AI Instructions": "تعليمات الذكاء الاصطناعي",
  Bio: "نبذة",
  "Current Weakness Summary": "ملخص نقاط الضعف الحالي",
  "Loading profile...": "جاري تحميل الملف الشخصي...",
  "Loading quizzes...": "جاري تحميل الاختبارات...",
  "Loading flashcard sets...": "جاري تحميل البطاقات...",
  "Loading progress...": "جاري تحميل التقدم...",
  "No quizzes yet": "لا توجد اختبارات بعد",
  "No flashcards yet": "لا توجد بطاقات بعد",
  "Course Progress": "تقدم الكورس",
  "Subject filter": "تصفية حسب المادة",
  "All subjects": "كل المواد",
  "Choose a subject to show progress only for the courses inside it.":
    "اختر مادة لعرض تقدم الكورسات الموجودة داخلها فقط.",
  "No active courses are available in this subject.":
    "لا توجد كورسات نشطة متاحة في هذه المادة.",
  "Recent Quiz Attempts": "محاولات الاختبارات الأخيرة",
  "Quiz Attempt": "محاولة الاختبار",
  "Enrolled Courses": "الكورسات المسجلة",
  "Quiz Attempts": "محاولات الاختبار",
  "Best Score": "أفضل نتيجة",
  "Average Score": "متوسط النتيجة",
  "Chat Sessions": "جلسات المحادثة",
  "Student Messages": "رسائل الطالب",
  "No enrolled courses yet": "لا توجد كورسات مسجلة بعد",
  "Browse Courses": "تصفح الكورسات",
  "No quiz attempts yet.": "لا توجد محاولات اختبار بعد.",
  "Correct": "صحيح",
  "Incorrect": "غير صحيح",
  "Selected Choice": "الإجابة المختارة",
  "Correct Choice": "الإجابة الصحيحة",
  "Quiz": "اختبار",
  "Course": "الكورس",
  Questions: "الأسئلة",
  Attempts: "المحاولات",
  Action: "الإجراء",
  Ready: "جاهز",
  Completed: "مكتمل",
  Sets: "المجموعات",
  "Flashcard Review": "مراجعة البطاقات",
  Front: "الأمام",
  Back: "الخلف",
  "Click to flip": "اضغط للقلب",
  "All enrolled courses": "كل الكورسات المسجلة",
  "Filter by course": "تصفية حسب الكورس",
  "Browse active courses": "تصفح الكورسات النشطة",
  "Loading active courses...": "جاري تحميل الكورسات النشطة...",
  "No active courses are available right now.": "لا توجد كورسات نشطة حالياً.",
  "No courses match your search.": "لا توجد كورسات تطابق البحث.",
  Enroll: "تسجيل",
  Enrolled: "مسجل",
  "Enrolling...": "جاري التسجيل...",
  "Open Notebook": "فتح الدفتر",
  "Course Notebook": "دفتر الكورس",
  "Use the course resources and chat with the AI tutor in one workspace.":
    "استخدم مصادر الكورس وتحدث مع المدرس الذكي في مساحة واحدة.",
  "Back to Courses": "العودة إلى الكورسات",
  "Study Tools": "أدوات الدراسة",
  Cards: "البطاقات",
  "Open Quizzes": "فتح الاختبارات",
  "Open Cards": "فتح البطاقات",
  "Chat History": "سجل المحادثات",
  "New Chat": "محادثة جديدة",
  "Loading chat history...": "جاري تحميل سجل المحادثات...",
  "No previous chats yet": "لا توجد محادثات سابقة بعد",
  "Start a new chat to save your conversation here.":
    "ابدأ محادثة جديدة لحفظها هنا.",
  "No messages yet": "لا توجد رسائل بعد",
  "AI Tutor Chat": "محادثة المدرس الذكي",
  "Ask about this course": "اسأل عن هذا الكورس",
  "The AI tutor will search the course PDFs and answer using the most relevant extracted chunks.":
    "سيبحث المدرس الذكي في ملفات PDF الخاصة بالكورس ويجيب باستخدام المقاطع الأكثر صلة.",
  "AI tutor is working": "المدرس الذكي يعمل الآن",
  "Reading your question...": "جاري قراءة سؤالك...",
  "Searching the course resources...": "جاري البحث في مصادر الكورس...",
  "Selecting the most relevant PDF chunks...": "جاري اختيار مقاطع PDF الأكثر صلة...",
  "Preparing a grounded answer...": "جاري إعداد إجابة موثقة...",
  "Go to end": "الانتقال إلى النهاية",
  "Ask a question about the course resources...": "اسأل سؤالاً عن مصادر الكورس...",
  Send: "إرسال",
  "All Chat History": "سجل المحادثات الكامل",
  "Search previous conversations...": "ابحث في المحادثات السابقة...",
  "No conversations found.": "لم يتم العثور على محادثات.",
  "Delete this practice quiz and all of its attempts?":
    "هل تريد حذف اختبار التدريب هذا وكل محاولاته؟",
  "Tutor source": "مصدر المدرس",
  Citations: "المراجع",
  You: "أنت",
  "AI Tutor": "المدرس الذكي",
  Unenroll: "إلغاء التسجيل",
  "Unenrolling...": "جاري إلغاء التسجيل...",
  Cancel: "إلغاء",
  "Unenroll from this course?": "إلغاء التسجيل من هذا الكورس؟",
  "Page not found": "الصفحة غير موجودة",
  "The page you're looking for doesn't exist.": "الصفحة التي تبحث عنها غير موجودة.",
  "Go home": "العودة للرئيسية",
  "This page didn't load": "تعذر تحميل هذه الصفحة",
  "Something went wrong. Try refreshing or head back home.": "حدث خطأ ما. حاول التحديث أو عد للرئيسية.",
  "Try again": "حاول مرة أخرى",
  "Teacher workspace": "مساحة المدرس",
  "Student workspace": "مساحة الطالب",
  "A live overview of your courses, learner activity, and generated weakness reports.":
    "نظرة مباشرة على الكورسات ونشاط الطلاب وتقارير نقاط الضعف المولدة.",
  "Loading analytics...": "جاري تحميل التحليلات...",
  Students: "الطلاب",
  "Weak Topics": "المواضيع الضعيفة",
  Resources: "المصادر",
  "Flashcard Sets": "مجموعات البطاقات",
  "Course Activity": "نشاط الكورسات",
  "Create a course to start collecting analytics.": "أنشئ كورساً لبدء جمع التحليلات.",
  "Recent Weakness Reports": "تقارير نقاط الضعف الأخيرة",
  "No weakness reports generated yet.": "لم يتم إنشاء تقارير نقاط ضعف بعد.",
  "Weakness Report": "تقرير نقاط الضعف",
  "Loading report...": "جاري تحميل التقرير...",
  "Generated At": "تاريخ الإنشاء",
  "Generated": "تم الإنشاء",
  "Summary": "الملخص",
  "Recommendations": "التوصيات",
  "No recommendations yet.": "لا توجد توصيات بعد.",
  "No attempts": "لا توجد محاولات",
  "Not answered": "لم تتم الإجابة",
  "Loading attempt...": "جاري تحميل المحاولة...",
  "Profile Settings": "إعدادات الملف الشخصي",
  "Twin Profile": "ملف التوأم",
  "Teaching Style": "أسلوب الشرح",
  "Edit Profile Guidance": "تعديل توجيهات الملف",
  "Loading courses...": "جاري تحميل الكورسات...",
  "No courses yet": "لا توجد كورسات بعد",
  "Create Course": "إنشاء كورس",
  "Style Knowledge": "معرفة الأسلوب",
  "Teaching Examples": "أمثلة الشرح",
  "Style Files": "ملفات الأسلوب",
  "Add teaching style evidence": "إضافة دلائل على أسلوب الشرح",
  "Write a short example or upload a PDF/TXT file that shows how you explain topics.":
    "اكتب مثالاً قصيراً أو ارفع ملف PDF/TXT يوضح طريقة شرحك للمواضيع.",
  "Teaching example": "مثال شرح",
  "Paste a teaching explanation, tone sample, or preferred instruction style...":
    "الصق شرحاً تعليمياً أو عينة من الأسلوب أو طريقة التوجيه المفضلة...",
  "Reference file": "ملف مرجعي",
  "Save Style Reference": "حفظ مرجع الأسلوب",
  "Saving reference...": "جاري حفظ المرجع...",
  "Saved style reference.": "تم حفظ مرجع الأسلوب.",
  "Search examples...": "البحث في الأمثلة...",
  "Search files...": "البحث في الملفات...",
  "View All": "عرض الكل",
  "Manage Examples": "إدارة الأمثلة",
  "Manage Files": "إدارة الملفات",
  "No teaching examples yet": "لا توجد أمثلة شرح بعد",
  "No style files yet": "لا توجد ملفات أسلوب بعد",
  "Delete": "حذف",
  "Update": "تحديث",
  "Updating...": "جاري التحديث...",
  "Deleting...": "جاري الحذف...",
  "Resource role": "دور المصدر",
  "Course material": "مادة الكورس",
  "Teaching style example": "مثال على أسلوب الشرح",
  "Upload Resource": "رفع مصدر",
  "Upload a resource": "رفع مصدر",
  "PDF or TXT, up to 200 MB.": "ملف PDF أو TXT بحجم أقصى 200 ميجابايت.",
  "Upload the first PDF or TXT resource for this course.":
    "ارفع أول مصدر PDF أو TXT لهذا الكورس.",
  "Choose PDF or TXT File": "اختر ملف PDF أو TXT",
  "Upload Shared Resource": "رفع مصدر مشترك",
  "This file is used as a shared teaching-style reference.":
    "يُستخدم هذا الملف كمرجع مشترك لأسلوب التدريس.",
  "Upload a PDF or TXT file that demonstrates your teaching voice. It will be available to every course. Maximum size: 50 MB.":
    "ارفع ملف PDF أو TXT يوضح أسلوبك في التدريس. سيكون متاحاً لكل كورس. الحجم الأقصى 50 ميجابايت.",
  "Upload course PDF or TXT resources here, then generate a syllabus from the extracted text.":
    "ارفع مصادر PDF أو TXT الخاصة بالكورس هنا، ثم ولّد الخطة من النص المستخرج.",
  "Uploading...": "جاري الرفع...",
  "Create New Course": "إنشاء كورس جديد",
  "Course Title": "عنوان الكورس",
  Subject: "المادة",
  Description: "الوصف",
  "Learning Objectives": "أهداف التعلم",
  "What students will learn...": "ما الذي سيتعلمه الطلاب...",
  "Creating...": "جاري الإنشاء...",
  "Open Course": "فتح الكورس",
  active: "نشط",
  draft: "مسودة",
  archived: "مؤرشف",
};

const extraTranslations: Record<string, string> = {
  "An intelligent learning platform that helps teachers build a Digital Twin and helps students study in a personalized way.":
    "منصة تعليمية ذكية تساعد المدرس على بناء توأم رقمي وتساعد الطالب على التعلم بطريقة شخصية.",
  "PDF Resources": "مصادر PDF",
  "Weakness Analysis": "تحليل نقاط الضعف",
  "Generate and refine course plans from your course details and uploaded resources.":
    "ولّد وعدّل خطط الكورسات من تفاصيل الكورس والمصادر المرفوعة.",
  "Profile Settings": "إعدادات الملف الشخصي",
  "Add Teaching Style Example": "إضافة مثال على أسلوب الشرح",
  Example: "مثال",
  "Style file": "ملف الأسلوب",
  "TXT files become teaching examples. PDFs are processed as style references for the AI tutor.":
    "ملفات TXT تتحول إلى أمثلة شرح. وملفات PDF تتم معالجتها كمراجع أسلوب للمدرس الذكي.",
  "Selected file": "الملف المحدد",
  "Save Style Input": "حفظ مدخل الأسلوب",
  "Typed Style Examples": "أمثلة الأسلوب المكتوبة",
  "Uploaded Style Files": "ملفات الأسلوب المرفوعة",
  "View more": "عرض المزيد",
  "Loading examples...": "جاري تحميل الأمثلة...",
  "Select a course to view teaching style examples.": "اختر كورساً لعرض أمثلة أسلوب الشرح.",
  "No examples yet": "لا توجد أمثلة بعد",
  "Loading style files...": "جاري تحميل ملفات الأسلوب...",
  "No style files uploaded": "لا توجد ملفات أسلوب مرفوعة",
  "Search examples": "البحث في الأمثلة",
  "Search files": "البحث في الملفات",
  "No examples match your search.": "لا توجد أمثلة تطابق البحث.",
  "No style files match your search.": "لا توجد ملفات أسلوب تطابق البحث.",
  "Not configured yet.": "لم يتم الإعداد بعد.",
  Edit: "تعديل",
  "Save Changes": "حفظ التغييرات",
  "Completed PDF files are fed into the AI tutor as teaching style references.":
    "ملفات PDF المكتملة تُرسل إلى المدرس الذكي كمراجع لأسلوب الشرح.",
  "Delete this teaching style example?": "هل تريد حذف مثال أسلوب الشرح هذا؟",
  "Write an example or upload a PDF/TXT style reference.": "اكتب مثالاً أو ارفع مرجع أسلوب PDF/TXT.",
  "Upload a PDF or TXT file for teaching style references.": "ارفع ملف PDF أو TXT لمراجع أسلوب الشرح.",
  "The selected text file is empty.": "ملف النص المحدد فارغ.",
  "Paste or write an explanation that sounds like your teaching style":
    "الصق أو اكتب شرحاً يشبه أسلوبك في التدريس",
  "Syllabus Draft": "مسودة الخطة",
  Updated: "تم التحديث",
  Generate: "توليد",
  Save: "حفظ",
  "Loading syllabus...": "جاري تحميل الخطة...",
  "Select a course to manage its syllabus.": "اختر كورساً لإدارة خطته.",
  "Source text or instructions": "النص المصدر أو التعليمات",
  "Paste curriculum notes, weekly goals, unit outlines, or instructions for the generated syllabus.":
    "الصق ملاحظات المنهج أو الأهداف الأسبوعية أو مخططات الوحدات أو تعليمات للخطة المولدة.",
  "PDF sources": "مصادر PDF",
  "Upload course PDFs here, then generate a syllabus from the extracted text.":
    "ارفع ملفات PDF الخاصة بالكورس هنا، ثم ولّد خطة من النص المستخرج.",
  "tutor source": "مصدر مدرس",
  "tutor sources": "مصادر مدرس",
  Clear: "مسح",
  "Generated syllabus draft": "مسودة الخطة المولدة",
  "Generate from pasted text and uploaded PDFs, then make final edits here.":
    "ولّد من النص الملصق وملفات PDF المرفوعة، ثم أجرِ التعديلات النهائية هنا.",
  "Not saved yet": "لم يتم الحفظ بعد",
  completed: "مكتمل",
  processing: "قيد المعالجة",
  uploaded: "مرفوع",
  failed: "فشل",
  "Search by title, teacher, subject, or description...": "ابحث بالعنوان أو المدرس أو المادة أو الوصف...",
  "Loading your courses...": "جاري تحميل كورساتك...",
  "You are not enrolled in any courses yet": "لم تسجل في أي كورس بعد",
  "Browse active courses and enroll to start asking the AI tutor.": "تصفح الكورسات النشطة وسجل لتبدأ سؤال المدرس الذكي.",
  Active: "نشط",
  Draft: "مسودة",
  Archived: "مؤرشف",
  "Add New Course": "إضافة كورس جديد",
  "Create a new course": "إنشاء كورس جديد",
  Title: "العنوان",
  Grade: "المرحلة",
  "e.g. Intro to Machine Learning": "مثال: مقدمة في تعلم الآلة",
  "Computer Science": "علوم الحاسوب",
  "Create your first course to begin building your Digital Twin.": "أنشئ أول كورس لتبدأ بناء التوأم الرقمي.",
  "Try Again": "حاول مرة أخرى",
  "No quizzes match this course filter.": "لا توجد اختبارات تطابق فلتر هذا الكورس.",
  "Delete this quiz?": "هل تريد حذف هذا الاختبار؟",
  "Delete Quiz": "حذف الاختبار",
  "Deleting...": "جارٍ الحذف...",
  "We could not delete this quiz. Please try again.":
    "تعذّر حذف هذا الاختبار. يرجى المحاولة مرة أخرى.",
  "Open an enrolled course and generate a quiz from its processed resources.": "افتح كورساً مسجلاً وولّد اختباراً من مصادره المعالجة.",
  "Loading questions...": "جاري تحميل الأسئلة...",
  "Quiz submitted": "تم تسليم الاختبار",
  "Previous Attempt": "المحاولة السابقة",
  "Your answer": "إجابتك",
  "Your answer:": "إجابتك:",
  "Correct answer": "الإجابة الصحيحة",
  "Correct answer:": "الإجابة الصحيحة:",
  "See a sample answer": "عرض إجابة نموذجية",
  "No answer": "لا توجد إجابة",
  "No flashcard sets match this course filter.": "لا توجد مجموعات بطاقات تطابق فلتر هذا الكورس.",
  "Delete this flashcard set?": "هل تريد حذف مجموعة البطاقات؟",
  "Delete Flashcards": "حذف البطاقات",
  "We could not delete this flashcard set. Please try again.":
    "تعذّر حذف مجموعة البطاقات. يرجى المحاولة مرة أخرى.",
  "Generate Subject Draft": "إنشاء مسودة المادة",
  "Save Draft Changes": "حفظ تعديلات المسودة",
  "Choose File": "اختيار ملف",
  "Generation instructions (optional)": "تعليمات الإنشاء (اختيارية)",
  "Subject syllabus draft": "مسودة خطة المادة",
  "Course progression": "تسلسل الكورسات",
  "Resource upload course": "الكورس المستهدف لرفع المصادر",
  "Open an enrolled course and generate flashcards from its processed resources.": "افتح كورساً مسجلاً وولّد بطاقات من مصادره المعالجة.",
  "Loading cards...": "جاري تحميل البطاقات...",
  Cards: "البطاقات",
  cards: "بطاقات",
  Best: "الأفضل",
  Average: "المتوسط",
  "Enrolled Students": "الطلاب المسجلون",
  "Loading students...": "جاري تحميل الطلاب...",
  "No enrolled students": "لا يوجد طلاب مسجلون",
  "Learners will appear here after enrolling in this course.":
    "سيظهر الطلاب هنا بعد تسجيلهم في هذا الكورس.",
  "Search by name or email": "ابحث بالاسم أو البريد الإلكتروني",
  "Search students by name or email": "البحث عن الطلاب بالاسم أو البريد الإلكتروني",
  "No matching students": "لا يوجد طلاب مطابقون",
  "Try another name or email address.": "جرّب اسماً أو عنوان بريد إلكتروني آخر.",
  "Select a student after learners enroll in this course.":
    "اختر طالباً بعد تسجيل الطلاب في هذا الكورس.",
  "Generate Report": "إنشاء تقرير",
  "Generating...": "جاري الإنشاء...",
  "Latest Quiz Attempt": "آخر محاولة اختبار",
  "Latest Chat": "آخر محادثة",
  "Student Quizzes": "اختبارات الطالب",
  "Practice quizzes generated by this student for the current course.":
    "اختبارات تدريبية أنشأها هذا الطالب للكورس الحالي.",
  "This student has not generated a quiz for this course yet.":
    "لم ينشئ هذا الطالب اختباراً لهذا الكورس بعد.",
  "Not attempted": "لم تتم المحاولة",
  "Review latest attempt": "مراجعة آخر محاولة",
  "Student Flashcards": "بطاقات الطالب",
  "Open a set to review the generated cards.":
    "افتح مجموعة لمراجعة البطاقات التي تم إنشاؤها.",
  "This student has not generated flashcards for this course yet.":
    "لم ينشئ هذا الطالب بطاقات لهذا الكورس بعد.",
  "Review cards": "مراجعة البطاقات",
  "Current course": "الكورس الحالي",
  "Statistics shown per this specific course.":
    "الإحصاءات المعروضة خاصة بهذا الكورس.",
  "Open analytics": "فتح التحليلات",
  "Correct Answers": "الإجابات الصحيحة",
  "Avg Score": "متوسط النتيجة",
  "No courses match this search.": "لا توجد كورسات تطابق هذا البحث.",
  "Syrian curriculum details (optional)": "تفاصيل المنهاج السوري (اختيارية)",
  "Source type": "نوع المصدر",
  "Official textbook": "كتاب رسمي",
  "Teacher notes": "ملاحظات المدرس",
  Worksheet: "ورقة عمل",
  "Supplementary material": "مادة إضافية",
  "Education track": "المسار التعليمي",
  "Not specified": "غير محدد",
  General: "عام",
  Scientific: "علمي",
  Literary: "أدبي",
  Vocational: "مهني",
  Other: "أخرى",
  "Academic year": "العام الدراسي",
  Edition: "الطبعة",
  "Unit title": "عنوان الوحدة",
  "Chapter title": "عنوان الفصل",
  "Academic year, e.g. 2025–2026": "العام الدراسي، مثال: 2025–2026",
  "Style example": "مثال على أسلوب الشرح",
  "Answer every quiz question once before submitting.":
    "أجب عن كل سؤال مرة واحدة قبل تسليم الاختبار.",
  "Write an answer for the free-text question before submitting.":
    "اكتب إجابة للسؤال النصي قبل تسليم الاختبار.",
  "Choose one of the available options for every multiple-choice question.":
    "اختر أحد الخيارات المتاحة لكل سؤال اختيار من متعدد.",
};

const completeUiTranslations: Record<string, string> = {
  "Add Subject": "إضافة مادة",
  "Add Course": "إضافة كورس",
  "Create a new subject": "إنشاء مادة جديدة",
  "Edit subject": "تعديل المادة",
  "Create Subject": "إنشاء المادة",
  "Delete subject": "حذف المادة",
  "Delete this subject and all of its courses?": "هل تريد حذف هذه المادة وكل كورساتها؟",
  "Create your first subject, then open it to add courses.":
    "أنشئ مادتك الأولى، ثم افتحها لإضافة الكورسات.",
  "Narrow the subject list to the grade you want to teach.":
    "اعرض مواد المرحلة التي تريد تدريسها.",
  "Try a different grade or clear the filter to see every subject.":
    "جرّب مرحلة أخرى أو امسح الفلتر لعرض كل المواد.",
  "View Courses": "عرض الكورسات",
  "Back to Subjects": "العودة إلى المواد",
  "Open a subject to manage the courses inside it.":
    "افتح مادة لإدارة الكورسات الموجودة فيها.",
  "Find a course in this subject by typing part of its name.":
    "ابحث عن كورس في هذه المادة بكتابة جزء من اسمه.",
  "Try a different course name or clear the search field.":
    "جرّب اسم كورس آخر أو امسح حقل البحث.",
  "Add the first learning unit for": "أضف أول وحدة تعليمية لـ",
  "this subject": "هذه المادة",
  "Go back to the subjects page and open a valid subject.":
    "ارجع إلى صفحة المواد وافتح مادة صالحة.",
  "Loading subject...": "جاري تحميل المادة...",
  "Course Workspace": "مساحة عمل الكورس",
  "Manage the course details and the PDFs learners use for AI chat, quizzes, and flashcards.":
    "أدر تفاصيل الكورس وملفات PDF التي يستخدمها الطلاب للمحادثة والاختبارات والبطاقات.",
  "Loading course...": "جاري تحميل الكورس...",
  "Course Menu": "قائمة الكورس",
  "Course Overview": "نظرة عامة على الكورس",
  "Course Resources": "مصادر الكورس",
  "Delete Course": "حذف الكورس",
  "Delete this course?": "هل تريد حذف هذا الكورس؟",
  "Delete Resource": "حذف المصدر",
  "Delete this resource?": "هل تريد حذف هذا المصدر؟",
  "Edit resource": "تعديل المصدر",
  "Display name": "اسم العرض",
  "Course content": "محتوى الكورس",
  "Tutor style example": "مثال على أسلوب المدرس",
  "Style examples can later help the AI match the tutor&apos;s teaching style.":
    "يمكن لأمثلة الأسلوب مساعدة الذكاء الاصطناعي على محاكاة أسلوب المدرس.",
  "No resources uploaded": "لا توجد مصادر مرفوعة",
  "Loading resources...": "جاري تحميل المصادر...",
  "Course-specific statistics": "إحصاءات الكورس",
  "These numbers are for": "هذه الأرقام خاصة بـ",
  "only.": "فقط.",
  "Question / Topic": "السؤال / الموضوع",
  "No report available": "لا يوجد تقرير متاح",
  "No weak questions detected": "لم يتم اكتشاف أسئلة ضعيفة",
  "Generating report for": "جاري إنشاء تقرير لـ",
  "Export PDF": "تصدير PDF",
  "Latest Quiz": "آخر اختبار",
  "Missed": "غير صحيح",
  "weak question": "سؤال ضعيف",
  "· Not attempted": "· لم تتم المحاولة",
  "Courses for": "كورسات",
  "Subject and Course Sequence": "المادة وتسلسل الكورسات",
  "Define one subject-wide plan from the ordered courses and all of their materials.":
    "حدّد خطة واحدة للمادة اعتماداً على الكورسات المرتبة وكل موادها.",
  "Select a subject to manage its syllabus.": "اختر مادة لإدارة خطتها.",
  "Choose a course for uploads": "اختر كورساً لرفع الملفات",
  "No courses created": "لم يتم إنشاء كورسات",
  "Create a course in": "أنشئ كورساً في",
  "before generating its syllabus.": "قبل إنشاء خطتها.",
  "Files uploaded on this page are stored in this course, while syllabus generation uses materials from every course in the subject.":
    "تُحفظ الملفات المرفوعة هنا في هذا الكورس، بينما يستخدم إنشاء الخطة مواد كل كورسات المادة.",
  "Arrange the order in which the subject should build from one course to the next.":
    "رتّب الكورسات بحسب التسلسل الذي تبني فيه المادة مفاهيمها.",
  "Course source files": "ملفات مصادر الكورس",
  "Add PDF or TXT material to the selected upload course. The generated subject syllabus uses processed resources from all ordered courses.":
    "أضف ملفات PDF أو TXT إلى الكورس المحدد. تستخدم خطة المادة مصادر كل الكورسات المرتبة بعد معالجتها.",
  "Add broad goals, curriculum requirements, or instructions for the next generated subject draft.":
    "أضف الأهداف العامة أو متطلبات المنهج أو تعليمات المسودة التالية.",
  "These instructions are used only when you click Generate Subject Draft. Generating creates and saves a new draft. Use Save Draft Changes only after manually editing the draft below.":
    "تُستخدم هذه التعليمات عند الضغط على إنشاء مسودة المادة. ينشئ التوليد مسودة جديدة ويحفظها. استخدم حفظ تعديلات المسودة بعد تعديلها يدوياً.",
  "Generate a subject-wide draft from all course materials, then make any final edits here.":
    "أنشئ مسودة للمادة من مواد جميع الكورسات، ثم أجرِ تعديلاتك النهائية هنا.",
  "Replace the saved syllabus draft?": "هل تريد استبدال مسودة الخطة المحفوظة؟",
  "Generating again replaces the current draft. A revision copy will be kept on the server. Save any manual changes first if you want them included in that revision.":
    "سيستبدل التوليد الجديد المسودة الحالية مع الاحتفاظ بنسخة مراجعة على الخادم. احفظ تعديلاتك اليدوية أولاً لتضمينها.",
  "Replace and generate": "استبدال وإنشاء",
  "Unsaved changes": "تغييرات غير محفوظة",
  "Discard changes": "تجاهل التغييرات",
  "Shared Twin Profile": "ملف التوأم المشترك",
  "One teaching voice, shared across every subject, course, and grade you teach.":
    "أسلوب تدريس واحد مشترك بين كل المواد والكورسات والمراحل التي تدرّسها.",
  "How sharing works": "كيف تعمل المشاركة",
  "The profile, examples, and reference files on this page are used whenever your AI tutor responds, regardless of the learner's subject, course, or grade.":
    "يُستخدم الملف والأمثلة والمراجع في هذه الصفحة كلما أجاب المدرس الذكي، بغض النظر عن مادة الطالب أو كورسه أو مرحلته.",
  "Write an explanation that captures how you teach. This will guide every course.":
    "اكتب شرحاً يعكس أسلوبك في التدريس ليُستخدم في كل كورساتك.",
  "Save Shared Example": "حفظ المثال المشترك",
  "Shared Reference File": "ملف مرجعي مشترك",
  "Shared Style Examples": "أمثلة الأسلوب المشتركة",
  "Shared Style Files": "ملفات الأسلوب المشتركة",
  "Shared across all courses": "مشترك بين كل الكورسات",
  "No shared examples yet.": "لا توجد أمثلة مشتركة بعد.",
  "No shared reference files yet.": "لا توجد ملفات مرجعية مشتركة بعد.",
  "Loading files...": "جاري تحميل الملفات...",
  "Delete this shared teaching style example?":
    "هل تريد حذف مثال أسلوب التدريس المشترك؟",
  "Latest Attempt Review Queue": "قائمة مراجعة أحدث المحاولات",
  "Choose one subject to show only its course analytics, or keep the full teacher view.":
    "اختر مادة لعرض تحليلات كورساتها فقط، أو احتفظ بعرض المدرس الكامل.",
  "Subject scope": "نطاق المادة",
  "Filtered analytics": "التحليلات المفلترة",
  "Free Text Answers": "الإجابات النصية",
  "Teacher Reviews": "مراجعات المدرس",
  "Search student, email, course, or quiz":
    "ابحث عن طالب أو بريد أو كورس أو اختبار",
  "Loading attempts...": "جاري تحميل المحاولات...",
  "latest attempts": "أحدث المحاولات",
  "No email": "لا يوجد بريد",
  "Student answer": "إجابة الطالب",
  "Review score": "مراجعة الدرجة",
  "Review feedback": "مراجعة الملاحظات",
  "Add teacher feedback...": "أضف ملاحظات المدرس...",
  "Save Review": "حفظ المراجعة",
  "This is not the latest attempt for this student and quiz. Phase 3 review is only allowed on the latest attempt.":
    "هذه ليست أحدث محاولة لهذا الطالب والاختبار. يمكن مراجعة أحدث محاولة فقط.",
  "No weak questions were detected for this report.":
    "لم يتم اكتشاف أسئلة ضعيفة في هذا التقرير.",
  "weak topic": "موضوع ضعيف",
  "weak topics": "مواضيع ضعيفة",
  "Loading your subjects...": "جاري تحميل موادك...",
  Browse: "تصفح",
  "Browse the subjects created for": "تصفح المواد المنشأة لـ",
  "Subjects for": "مواد",
  "No subjects match your search for": "لا توجد مواد تطابق بحثك عن",
  ", then enroll once to unlock all of their active courses.":
    "، ثم سجّل مرة واحدة للوصول إلى كل كورساتها النشطة.",
  "Unenroll from": "إلغاء التسجيل من",
  "Loading course notebook...": "جاري تحميل دفتر الكورس...",
  "You are not enrolled in this active course, or it is no longer available.":
    "أنت غير مسجل في هذا الكورس النشط، أو أنه لم يعد متاحاً.",
  "Highlighted Citation": "الاقتباس المحدد",
  "View more (": "عرض المزيد (",
  "View fewer": "عرض أقل",
  Enter: "إرسال",
  Card: "بطاقة",
  Question: "سؤال",
  "Write your answer": "اكتب إجابتك",
  "Type your answer here...": "اكتب إجابتك هنا...",
  "AI score": "درجة الذكاء الاصطناعي",
  "AI score:": "درجة الذكاء الاصطناعي:",
  "Teacher score": "درجة المدرس",
  "Teacher score:": "درجة المدرس:",
  "Written answer": "الإجابة المكتوبة",
  "Not graded": "لم يتم التقييم",
  "At least 8 characters": "ثمانية أحرف على الأقل",
  "Unable to create your account.": "تعذّر إنشاء حسابك.",
  "Enroll in courses, ask the AI tutor, take quizzes, and review flashcards.":
    "سجّل في الكورسات، واسأل المدرس الذكي، وحل الاختبارات، وراجع البطاقات.",
  "Learner workspace": "مساحة الطالب",
  "Tutor workspace": "مساحة المدرس",
  "Subject workspace": "مساحة المادة",
  "Log out": "تسجيل الخروج",
  "Coming soon": "قريباً",
  Sidebar: "القائمة الجانبية",
  "Displays the mobile sidebar.": "يعرض القائمة الجانبية على الهاتف.",
  "Toggle Sidebar": "إظهار أو إخفاء القائمة الجانبية",
  More: "المزيد",
  "More pages": "صفحات إضافية",
  "Go to next page": "الانتقال إلى الصفحة التالية",
  "Go to previous page": "الانتقال إلى الصفحة السابقة",
  "Next slide": "الشريحة التالية",
  "Previous slide": "الشريحة السابقة",
  Page: "صفحة",
  Remove: "إزالة",
  Retry: "إعادة المحاولة",
  "Remove upload": "إزالة الرفع",
  "Remove this failed upload?": "هل تريد إزالة هذا الرفع الفاشل؟",
  "We couldn’t add “": "تعذّرت إضافة «",
  "” and its stored file will be permanently deleted.":
    "» وسيُحذف ملفه المحفوظ نهائياً.",
  Biology: "علم الأحياء",
  "maya.chen": "maya.chen",
  "you@school.edu": "you@school.edu",
  PDF: "PDF",
  "- Generated": "- تم الإنشاء",
  "- Grade": "- المرحلة",
  "(Grade": "(المرحلة",
  "students enrolled": "طلاب مسجلون",
  courses: "كورسات",
  students: "طلاب",
  resources: "مصادر",
  questions: "أسئلة",
  "This permanently removes &quot;": "سيؤدي هذا إلى حذف «",
  'This permanently removes "': "سيؤدي هذا إلى حذف «",
  "&quot;, its enrollments, resources, quizzes, flashcards, and learner activity linked to the course.":
    "» نهائياً، بما في ذلك التسجيلات والمصادر والاختبارات والبطاقات ونشاط الطلاب المرتبط بالكورس.",
  '", its enrollments, resources, quizzes, flashcards, and learner activity linked to the course.':
    "» نهائياً، بما في ذلك التسجيلات والمصادر والاختبارات والبطاقات ونشاط الطلاب المرتبط بالكورس.",
  "This removes &quot;": "سيؤدي هذا إلى إزالة «",
  'This removes "': "سيؤدي هذا إلى إزالة «",
  "&quot; from the course resources. You can upload it again later if needed.":
    "» من مصادر الكورس. يمكنك رفعه مجدداً لاحقاً عند الحاجة.",
  '" from the course resources. You can upload it again later if needed.':
    "» من مصادر الكورس. يمكنك رفعه مجدداً لاحقاً عند الحاجة.",
  "&quot; from the course and from future syllabus generation.":
    "» من الكورس ومن عمليات إنشاء الخطة مستقبلاً.",
  '" from the course and from future syllabus generation.':
    "» من الكورس ومن عمليات إنشاء الخطة مستقبلاً.",
};

/**
 * Database-backed curriculum names need to work in both directions. Static UI
 * copy is authored in English and translated to Arabic, while imported Syrian
 * curriculum entities can be authored in either language.
 */
const curriculumEntityTranslations: Record<string, string> = {
  "English - Scientific Baccalaureate": "اللغة الإنجليزية - البكالوريا العلمي",
  "Social Studies - Grade 9": "الدراسات الاجتماعية - الصف التاسع",
  "Life Choices": "خيارات الحياة",
  Success: "النجاح",
  Medicine: "الطب",
  Engineering: "الهندسة",
  "Civil Rights": "الحقوق المدنية",
  "United Nations": "الأمم المتحدة",
  Microorganisms: "الكائنات الحية الدقيقة",
  "Facts about the Human Body": "حقائق عن جسم الإنسان",
  Citizenship: "المواطنة",
  "Culture Shock": "الصدمة الثقافية",
  "Artificial Intelligence": "الذكاء الاصطناعي",
  "Digital Literacy": "المهارات الرقمية",
  "Final Exam Practice and Answer Analysis": "التدريب على الامتحان النهائي وتحليل الإجابات",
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
};

const curriculumEntityTranslationsToEnglish = Object.fromEntries(
  Object.entries(curriculumEntityTranslations).map(([english, arabic]) => [arabic, english]),
) as Record<string, string>;

function translateValue(value: string, lang: EduLang = "ar") {
  const trimmed = value.trim();
  if (!trimmed) return value;
  const normalized = trimmed.replace(/\s+/g, " ");
  if (lang === "en") {
    const englishEntity =
      curriculumEntityTranslationsToEnglish[trimmed] ??
      curriculumEntityTranslationsToEnglish[normalized];
    return englishEntity ? value.replace(trimmed, englishEntity) : value;
  }

  const translated =
    curriculumEntityTranslations[trimmed] ??
    curriculumEntityTranslations[normalized] ??
    translations[trimmed] ??
    extraTranslations[trimmed] ??
    completeUiTranslations[trimmed] ??
    translations[normalized] ??
    extraTranslations[normalized] ??
    completeUiTranslations[normalized];
  if (translated) return value.replace(trimmed, translated);

  const dynamicTranslations: Array<[RegExp, (match: RegExpMatchArray) => string]> = [
    [/^Teacher workspace - (.+)$/u, (match) => `مساحة المدرس - ${match[1]}`],
    [/^Student workspace - (.+)$/u, (match) => `مساحة الطالب - ${match[1]}`],
    [/^(\d+) students enrolled$/u, (match) => `${match[1]} طالب مسجل`],
    [/^(\d+) students$/u, (match) => `${match[1]} طالب`],
    [/^(\d+) resources$/u, (match) => `${match[1]} مصدر`],
    [/^(\d+) weak topics$/u, (match) => `${match[1]} موضوع ضعيف`],
    [/^(\d+) questions$/u, (match) => `${match[1]} سؤال`],
    [/^(\d+) cards$/u, (match) => `${match[1]} بطاقة`],
    [/^Question (\d+)$/u, (match) => `السؤال ${match[1]}`],
    [/^Card (\d+) of (\d+)$/u, (match) => `البطاقة ${match[1]} من ${match[2]}`],
    [/^(\d+) of (\d+) answered$/u, (match) => `${match[1]} من ${match[2]} تمت الإجابة`],
    [/^with (.+)$/u, (match) => `مع ${match[1]}`],
    [/^(.+) with (.+)$/u, (match) => `${match[1]} مع ${match[2]}`],
    [/^Generated (.+)$/u, (match) => `تم الإنشاء ${match[1]}`],
    [/^Grade (.+)$/u, (match) => `المرحلة ${match[1]}`],
    [/^Subjects for (.+)$/u, (match) => `مواد ${match[1]}`],
    [/^Browse (.+) Subjects$/u, (match) => `تصفح مواد ${match[1]}`],
    [/^(\d+) courses$/u, (match) => `${match[1]} كورس`],
    [/^Latest score (\d+)%$/u, (match) => `آخر نتيجة ${match[1]}٪`],
    [/^Courses for (.+)$/u, (match) => `كورسات ${match[1]}`],
    [/^Enrolled (.+)$/u, (match) => `مسجل منذ ${match[1]}`],
    [/^Unenroll from (.+)\?$/u, (match) => `إلغاء التسجيل من ${match[1]}؟`],
    [/^Updated (.+)$/u, (match) => `تم التحديث ${match[1]}`],
    [/^(\d+) tutor source$/u, (match) => `${match[1]} مصدر مدرس`],
    [/^(\d+) tutor sources$/u, (match) => `${match[1]} مصادر مدرس`],
    [
      /^Created "(.+)" with (\d+) questions\.$/u,
      (match) => `تم إنشاء "${match[1]}" ويتضمن ${match[2]} أسئلة.`,
    ],
    [
      /^Created "(.+)" with (\d+) cards\.$/u,
      (match) => `تم إنشاء "${match[1]}" ويتضمن ${match[2]} بطاقات.`,
    ],
    [
      /^Delete "(.+)" and all of its practice attempts\?$/u,
      (match) => `هل تريد حذف "${match[1]}" وكل محاولات التدريب الخاصة به؟`,
    ],
    [
      /^Delete "(.+)" and all of its cards\?$/u,
      (match) => `هل تريد حذف "${match[1]}" وكل البطاقات الموجودة فيه؟`,
    ],
    [/^Delete "(.+)"\?$/u, (match) => `هل تريد حذف "${match[1]}"؟`],
    [/^Delete "(.+)" from style files\?$/u, (match) => `هل تريد حذف "${match[1]}" من ملفات الأسلوب؟`],
    [
      /^This removes "(.+)" from your enrolled courses\. You can enroll again later if the course is still active\.$/u,
      (match) =>
        `سيتم حذف "${match[1]}" من كورساتك المسجلة. يمكنك التسجيل مرة أخرى لاحقاً إذا بقي الكورس نشطاً.`,
    ],
  ];

  for (const [pattern, translate] of dynamicTranslations) {
    const match = normalized.match(pattern);
    if (match) return value.replace(trimmed, translate(match));
  }

  return value;
}

export function translateUiText(value: string, lang?: EduLang) {
  const currentLang =
    lang ??
    (typeof document !== "undefined" && document.documentElement.lang === "ar" ? "ar" : "en");
  return translateValue(value, currentLang);
}

function shouldSkipNode(node: Node) {
  const parent = node.parentElement;
  if (!parent) return true;
  return ["SCRIPT", "STYLE", "TEXTAREA", "INPUT"].includes(parent.tagName);
}

function resolveOriginalText(textNode: Text) {
  const current = textNode.nodeValue ?? "";
  const stored = textNodeOriginals.get(textNode);
  if (!stored) {
    textNodeOriginals.set(textNode, current);
    return current;
  }

  const arabicStored = translateValue(stored, "ar");
  const englishStored = translateValue(stored, "en");
  if (current !== stored && current !== arabicStored && current !== englishStored) {
    textNodeOriginals.set(textNode, current);
    return current;
  }

  return stored;
}

function resolveOriginalAttribute(
  originals: Record<string, string>,
  attr: string,
  current: string,
) {
  const stored = originals[attr];
  if (!stored) {
    originals[attr] = current;
    return current;
  }

  const arabicStored = translateValue(stored, "ar");
  const englishStored = translateValue(stored, "en");
  if (current !== stored && current !== arabicStored && current !== englishStored) {
    originals[attr] = current;
    return current;
  }

  return stored;
}

function applyLanguageToDom(lang: EduLang) {
  if (typeof document === "undefined") return;

  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const textNodes: Text[] = [];
  while (walker.nextNode()) {
    textNodes.push(walker.currentNode as Text);
  }

  for (const textNode of textNodes) {
    if (shouldSkipNode(textNode)) continue;
    const original = resolveOriginalText(textNode);
    const nextValue = translateValue(original, lang);
    if (textNode.nodeValue !== nextValue) {
      textNode.nodeValue = nextValue;
    }
  }

  const elements = document.querySelectorAll<HTMLElement>("[placeholder], [aria-label], [title]");
  elements.forEach((element) => {
    const originals = elementOriginals.get(element) ?? {};
    for (const attr of ["placeholder", "aria-label", "title"]) {
      const value = element.getAttribute(attr);
      if (!value) continue;
      const original = resolveOriginalAttribute(originals, attr, value);
      const nextValue = translateValue(original, lang);
      if (element.getAttribute(attr) !== nextValue) {
        element.setAttribute(attr, nextValue);
      }
    }
    elementOriginals.set(element, originals);
  });
}

export function EduLanguageProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [lang, setLangState] = useState<EduLang>(() => {
    if (typeof window === "undefined") return "en";
    const savedLang = localStorage.getItem("edumind_lang");
    return savedLang === "ar" ? "ar" : "en";
  });

  const setLang = useCallback((nextLang: EduLang) => {
    if (typeof window !== "undefined") {
      localStorage.setItem("edumind_lang", nextLang);
    }
    setLangState(nextLang);
    void queryClient.invalidateQueries({ refetchType: "active" });
  }, [queryClient]);

  useEffect(() => {
    if (typeof document === "undefined") return;
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
    applyLanguageToDom(lang);

    const observer = new MutationObserver(() => applyLanguageToDom(lang));
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      characterData: true,
      attributes: true,
      attributeFilter: ["placeholder", "aria-label", "title"],
    });
    return () => observer.disconnect();
  }, [lang]);

  useEffect(() => {
    function syncLanguage(event: StorageEvent) {
      if (event.key === "edumind_lang") {
        setLangState(event.newValue === "ar" ? "ar" : "en");
        void queryClient.invalidateQueries({ refetchType: "active" });
      }
    }
    window.addEventListener("storage", syncLanguage);
    return () => window.removeEventListener("storage", syncLanguage);
  }, [queryClient]);

  const value = useMemo<EduLanguageContextValue>(
    () => ({
      lang,
      setLang,
      dir: lang === "ar" ? "rtl" : "ltr",
      isArabic: lang === "ar",
    }),
    [lang, setLang],
  );

  return <EduLanguageContext.Provider value={value}>{children}</EduLanguageContext.Provider>;
}

export function useEduLang() {
  const context = useContext(EduLanguageContext);
  if (!context) {
    throw new Error("useEduLang must be used inside EduLanguageProvider.");
  }
  return context;
}

export function PageLoader() {
  return (
    <div className="edu-page-loader">
      <div className="edu-loader-card">
        <div className="edu-loader-mark">EduMind</div>
        <div className="edu-loader-line" />
      </div>
    </div>
  );
}
export function LanguageToggle({ lang, setLang }: LanguageToggleProps) {
  return (
    <div className="edu-lang-switch" aria-label="Language switcher">
      <button
        type="button"
        className={lang === "en" ? "is-active" : ""}
        onClick={() => setLang("en")}
      >
        EN
      </button>
      <button
        type="button"
        className={lang === "ar" ? "is-active" : ""}
        onClick={() => setLang("ar")}
      >
        AR
      </button>
    </div>
  );
}

export function EduFooter({ lang }: EduFooterProps) {
  const isArabic = lang === "ar";

  return (
    <footer className="edu-site-footer" dir={isArabic ? "rtl" : "ltr"}>
      <div className="edu-footer-inner">
        <div className="edu-footer-brand">
          <h2>EduMind</h2>
          <p>
            An intelligent learning platform that helps teachers build a Digital Twin and helps students study in a personalized way.
          </p>
        </div>
        <div className="edu-footer-col">
          <h3>Platform</h3>
          <Link to="/">Home</Link>
          <Link to="/select-role">Choose role</Link>
          <Link to="/login">Login</Link>
        </div>
        <div className="edu-footer-col">
          <h3>Workspaces</h3>
          <Link to="/tutor/subjects">Teacher space</Link>
          <Link to="/learner/courses">Student space</Link>
          <Link to="/tutor/digital-twin">Digital Twin</Link>
        </div>
        <div className="edu-footer-col">
          <h3>System</h3>
          <span>AI Tutor</span>
          <span>PDF Resources</span>
          <span>Weakness Analysis</span>
        </div>
      </div>
      <div className="edu-footer-bottom">
        <span>© 2026 EduMind</span>
        <span>Smart learning interface project</span>
      </div>
    </footer>
  );
}
