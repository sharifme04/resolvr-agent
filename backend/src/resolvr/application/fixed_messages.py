"""What the shop itself tells a customer. These words never come from the model."""

from enum import StrEnum
from typing import Final

from resolvr.domain.shop import Language


class FixedMessage(StrEnum):
    HANDED_OVER = "handed_over"
    DAILY_LIMIT = "daily_limit"
    AGENT_CONTINUES = "agent_continues"
    CLOSED = "closed"
    REFUND_PAID = "refund_paid"
    REFUND_REJECTED = "refund_rejected"
    REFUND_FAILED = "refund_failed"


_TEXTS: Final = {
    FixedMessage.HANDED_OVER: {
        Language.ENGLISH: "A member of our staff will take over from here and answer you in "
        "this chat.",
        Language.GERMAN: "Ab hier übernimmt ein Mitarbeiter und antwortet Ihnen in diesem Chat.",
        Language.BANGLA: "এখান থেকে আমাদের একজন কর্মী দায়িত্ব নিচ্ছেন। তিনি এই চ্যাটেই আপনাকে উত্তর দেবেন।",
    },
    FixedMessage.DAILY_LIMIT: {
        Language.ENGLISH: "This demo has used its AI budget for today, so the assistant cannot "
        "answer. Please try again tomorrow. Staff can still answer in this chat.",
        Language.GERMAN: "Diese Demo hat ihr KI-Budget für heute verbraucht, daher kann der "
        "Assistent nicht antworten. Bitte versuchen Sie es morgen wieder. Das Personal kann in "
        "diesem Chat weiterhin antworten.",
        Language.BANGLA: "আজকের জন্য এই ডেমোর এআই বাজেট শেষ, তাই সহকারী উত্তর দিতে পারছে না। আগামীকাল আবার "
        "চেষ্টা করুন। কর্মীরা এই চ্যাটে এখনো উত্তর দিতে পারবেন।",
    },
    FixedMessage.AGENT_CONTINUES: {
        Language.ENGLISH: "Our assistant continues from here.",
        Language.GERMAN: "Ab hier übernimmt wieder unser Assistent.",
        Language.BANGLA: "এখান থেকে আমাদের সহকারী আবার উত্তর দেবে।",
    },
    FixedMessage.CLOSED: {
        Language.ENGLISH: "This conversation is closed. Start a new one if you need more help.",
        Language.GERMAN: "Dieses Gespräch ist beendet. Wenn Sie noch etwas brauchen, beginnen Sie "
        "bitte ein neues.",
        Language.BANGLA: "এই কথোপকথন শেষ হয়েছে। আরও সাহায্য লাগলে নতুন করে শুরু করুন।",
    },
    FixedMessage.REFUND_PAID: {
        Language.ENGLISH: "Your refund of {amount} for order {order} has been paid.",
        Language.GERMAN: "Ihre Erstattung von {amount} für Bestellung {order} wurde ausgezahlt.",
        Language.BANGLA: "{order} নম্বর অর্ডারের জন্য আপনার {amount} রিফান্ড পাঠানো হয়েছে।",
    },
    FixedMessage.REFUND_REJECTED: {
        Language.ENGLISH: "Our staff checked your refund of {amount} for order {order} and could "
        "not approve it.",
        Language.GERMAN: "Unsere Mitarbeiter haben Ihre Erstattung von {amount} für die Bestellung "
        "{order} geprüft und konnten sie nicht genehmigen.",
        Language.BANGLA: "আমাদের কর্মীরা {order} নম্বর অর্ডারের {amount} রিফান্ড যাচাই করেছেন, কিন্তু অনুমোদন "
        "করতে পারেননি।",
    },
    FixedMessage.REFUND_FAILED: {
        Language.ENGLISH: "We could not send your refund of {amount} for order {order}. A member "
        "of our staff will look into it.",
        Language.GERMAN: "Ihre Erstattung von {amount} für die Bestellung {order} konnte nicht "
        "gesendet werden. Ein Mitarbeiter kümmert sich darum.",
        Language.BANGLA: "{order} নম্বর অর্ডারের {amount} রিফান্ড পাঠানো যায়নি। আমাদের একজন কর্মী বিষয়টি "
        "দেখবেন।",
    },
}


def fixed_text(message: FixedMessage, language: Language, **values: str) -> str:
    return _TEXTS[message][language].format(**values)
