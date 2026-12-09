from __future__ import annotations

from dataclasses import dataclass

from models import Level


@dataclass(frozen=True)
class CorpusWord:
    """Palabra del banco lexico con sus metadatos pedagogicos."""

    word: str
    clue_en: str
    example: str
    source: str
    static_hint: str
    synonym_hint: str = ""
    level: Level = Level.A1


@dataclass(frozen=True)
class CorpusBlock:
    """Bloque tematico que agrupa palabras para generar minicrucigramas."""

    block_id: str
    title: str
    theme: str
    order: int
    description: str
    words: tuple[CorpusWord, ...]


@dataclass(frozen=True)
class CorpusPack:
    """Corpus completo de un pack modular listo para generar grillas."""

    pack_id: str
    level: Level
    title: str
    version: int
    blocks: tuple[CorpusBlock, ...]


def _word(
    word: str,
    clue_en: str,
    example: str,
    source: str = "Oxford 3000",
    static_hint: str | None = None,
    synonym_hint: str = "",
) -> CorpusWord:
    return CorpusWord(
        word=word,
        clue_en=clue_en,
        example=example,
        source=source,
        static_hint=static_hint or clue_en,
        synonym_hint=synonym_hint,
    )


_DAILY_LIFE_WORDS: tuple[CorpusWord, ...] = (
    _word("SUN", "The bright star that gives us light during the day.", "The sun is hot today.", static_hint="daylight star", synonym_hint=""),
    _word("CUP", "A small container with a handle that you drink from.", "I drink tea from a cup.", static_hint="drinking mug", synonym_hint="mug"),
    _word("BED", "Furniture where you sleep at night.", "I go to bed at nine.", static_hint="sleep furniture", synonym_hint=""),
    _word("BAG", "A soft container used to carry things.", "My bag is on the chair.", static_hint="carry container", synonym_hint="sack"),
    _word("BOX", "A container with straight sides and usually a lid.", "The toys are in a box.", static_hint="square container", synonym_hint=""),
    _word("KEY", "A small metal object that opens a door.", "This key opens my house.", "teacher-authored", "door opener", ""),
    _word("DESK", "A table where you write, read, or study.", "My books are on the desk.", static_hint="study table", synonym_hint=""),
    _word("CHAIR", "Furniture with a seat and a back for one person.", "Please sit on the chair.", static_hint="seat furniture", synonym_hint="seat"),
    _word("TABLE", "Furniture with a flat top and legs.", "Dinner is on the table.", static_hint="flat-top furniture", synonym_hint=""),
    _word("DOOR", "The part of a room you open to go in or out.", "Please close the door.", static_hint="room entrance", synonym_hint=""),
    _word("LAMP", "A thing that gives light in a room.", "Turn on the lamp.", "teacher-authored", "room light", ""),
    _word("PHONE", "A device you use to call or message people.", "I call my friend on my phone.", "teacher-authored", "call device", "mobile"),
    _word("MAIL", "Messages you send and receive on a computer or phone.", "I read my mail every morning.", "teacher-authored", "digital messages", "email"),
    _word("CHAT", "To talk in a friendly and easy way.", "We chat after class.", "teacher-authored", "friendly talk", "talk"),
    _word("CODE", "Words or numbers used to give instructions to a computer.", "I learn code on my tablet.", "teacher-authored", "computer instructions", ""),
    _word("APP", "A program you use on a phone or computer.", "I open an app to study.", "teacher-authored", "phone program", ""),
    _word("TEXT", "A short message sent by phone.", "I send a text to my mom.", "teacher-authored", "short phone message", "message"),
    _word("CLOCK", "A device that shows the time.", "The clock is on the wall.", "teacher-authored", "time device", ""),
    _word("HOUSE", "A building where people live.", "We live in a small house.", static_hint="place to live", synonym_hint="home"),
    _word("BREAD", "A food made from flour and baked in an oven.", "I buy bread every day.", static_hint="baked food", synonym_hint=""),
)


_FOOD_WORDS: tuple[CorpusWord, ...] = (
    _word("APPLE", "A round fruit that can be red or green.", "I eat an apple every day.", static_hint="round fruit", synonym_hint=""),
    _word("BREAD", "A food made from flour and baked in an oven.", "She buys fresh bread.", static_hint="baked food", synonym_hint=""),
    _word("WATER", "A clear liquid that people drink.", "Please drink some water.", static_hint="clear drink", synonym_hint=""),
    _word("MILK", "A white drink that comes from cows.", "We have milk for breakfast.", static_hint="white drink", synonym_hint=""),
    _word("RICE", "Small white grains that you cook and eat.", "Rice is ready.", static_hint="cooked grains", synonym_hint=""),
    _word("EGG", "A round food with a shell that comes from a bird.", "The egg is hot.", static_hint="breakfast food", synonym_hint=""),
    _word("CAKE", "A sweet food made with flour, eggs, and sugar.", "We eat cake at parties.", static_hint="sweet dessert", synonym_hint=""),
    _word("FISH", "An animal that lives in water and can be eaten.", "Fish is good for dinner.", static_hint="water animal food", synonym_hint=""),
    _word("MEAT", "Food that comes from animals.", "He does not eat meat.", static_hint="animal food", synonym_hint=""),
    _word("SOUP", "A hot liquid food made from vegetables or meat.", "Soup is warm.", static_hint="hot liquid food", synonym_hint=""),
    _word("LEMON", "A yellow fruit with a sour taste.", "The lemon is very sour.", static_hint="sour yellow fruit", synonym_hint=""),
    _word("JUICE", "A drink made from fruit.", "I like orange juice.", "teacher-authored", "fruit drink", ""),
    _word("SALAD", "A cold dish of vegetables, often with leaves.", "We have salad with lunch.", "teacher-authored", "vegetable dish", ""),
    _word("TEA", "A hot drink made from leaves.", "She drinks tea at five.", static_hint="hot leaf drink", synonym_hint=""),
    _word("JAM", "A sweet food made from fruit, spread on bread.", "Put jam on the toast.", "teacher-authored", "sweet fruit spread", ""),
    _word("CORN", "A yellow vegetable that grows on a tall plant.", "We cook corn in water.", static_hint="yellow vegetable", synonym_hint=""),
    _word("PEAR", "A sweet fruit that is green or yellow.", "The pear is soft.", "teacher-authored", "sweet green fruit", ""),
    _word("PLUM", "A small round fruit that is purple or red.", "This plum is sweet.", "teacher-authored", "small purple fruit", ""),
    _word("BEAN", "A seed from a plant that you can eat.", "I like green beans.", "teacher-authored", "edible seed", ""),
    _word("TOAST", "Bread that is heated until it is brown.", "I eat toast with jam.", "teacher-authored", "crispy bread", ""),
)


_NATURE_WORDS: tuple[CorpusWord, ...] = (
    _word("CAT", "A small animal that often lives with people.", "The cat is on the bed.", static_hint="pet animal", synonym_hint=""),
    _word("DOG", "A friendly animal that often lives with people.", "My dog likes to run.", static_hint="pet that barks", synonym_hint=""),
    _word("BIRD", "An animal with feathers and wings.", "A bird is in the tree.", static_hint="feathered animal", synonym_hint=""),
    _word("FISH", "An animal that lives in water.", "The fish is in the lake.", static_hint="water animal", synonym_hint=""),
    _word("FROG", "A small green animal that jumps and lives near water.", "The frog jumps well.", static_hint="jumping green animal", synonym_hint=""),
    _word("BEAR", "A big strong animal with thick fur.", "The bear sleeps in winter.", static_hint="big furry animal", synonym_hint=""),
    _word("LION", "A big wild cat with a loud roar.", "The lion is strong.", static_hint="wild big cat", synonym_hint=""),
    _word("DUCK", "A bird that swims on water.", "The duck is on the lake.", static_hint="swimming bird", synonym_hint=""),
    _word("TREE", "A tall plant with a trunk and leaves.", "The tree is very old.", static_hint="tall plant", synonym_hint=""),
    _word("SUN", "The bright star that gives us light during the day.", "The sun is hot today.", static_hint="daylight star", synonym_hint=""),
    _word("RAIN", "Water that falls from the sky in drops.", "The rain is cold.", static_hint="water from sky", synonym_hint=""),
    _word("MOON", "The bright object that shines in the night sky.", "The moon is full.", static_hint="night sky light", synonym_hint=""),
    _word("STAR", "A small light that shines in the night sky.", "One star is very bright.", static_hint="night sky point", synonym_hint=""),
    _word("LAKE", "A large area of water with land around it.", "We swim in the lake.", static_hint="big water area", synonym_hint=""),
    _word("HILL", "A small mountain or a high area of land.", "The house is on a hill.", static_hint="small mountain", synonym_hint=""),
    _word("ROSE", "A flower with a sweet smell and thorns.", "The rose is red.", "teacher-authored", "flower with thorns", ""),
    _word("GOAT", "An animal with horns that lives on a farm.", "The goat eats grass.", "teacher-authored", "farm horned animal", ""),
    _word("WOLF", "A wild animal like a dog that lives in groups.", "The wolf is in the forest.", static_hint="wild dog-like animal", synonym_hint=""),
    _word("SNAKE", "A long animal with no legs that moves on the ground.", "The snake is long.", static_hint="long legless animal", synonym_hint=""),
    _word("HORSE", "A large animal that people can ride.", "The horse runs fast.", static_hint="animal to ride", synonym_hint=""),
    _word("SHEEP", "A farm animal with thick wool.", "The sheep is white.", static_hint="wool farm animal", synonym_hint=""),
)


_SCHOOL_WORDS: tuple[CorpusWord, ...] = (
    _word("BOOK", "A set of pages with words that you read.", "I read a book at night.", static_hint="reading pages", synonym_hint=""),
    _word("PEN", "A tool for writing with ink.", "Can I use your pen?", static_hint="ink writing tool", synonym_hint=""),
    _word("BAG", "A soft container used to carry things.", "My school bag is heavy.", static_hint="carry container", synonym_hint="sack"),
    _word("DESK", "A table where you write, read, or study.", "My books are on the desk.", static_hint="study table", synonym_hint=""),
    _word("NOTE", "A short written message or words you write down.", "I write a note to my friend.", "teacher-authored", "short written message", ""),
    _word("PAGE", "One side of a sheet in a book.", "Open the book to page ten.", static_hint="book side", synonym_hint=""),
    _word("NAME", "The word that you use to call a person or thing.", "My name is Ana.", static_hint="personal word", synonym_hint=""),
    _word("GIRL", "A young female person.", "The girl is reading.", static_hint="young female", synonym_hint=""),
    _word("BOY", "A young male person.", "The boy is playing.", static_hint="young male", synonym_hint=""),
    _word("MAN", "An adult male person.", "The man is tall.", static_hint="adult male", synonym_hint=""),
    _word("WOMAN", "An adult female person.", "The woman is a teacher.", static_hint="adult female", synonym_hint=""),
    _word("CLASS", "A group of students who learn together.", "Our class is small.", static_hint="student group", synonym_hint=""),
    _word("CHILD", "A young person.", "The child is happy.", static_hint="young person", synonym_hint="kid"),
    _word("AUNT", "The sister of your mother or father.", "My aunt lives near us.", static_hint="parent's sister", synonym_hint=""),
    _word("UNCLE", "The brother of your mother or father.", "My uncle is kind.", static_hint="parent's brother", synonym_hint=""),
    _word("PAPER", "A thin material used for writing or printing.", "I need some paper and a pen.", static_hint="writing material", synonym_hint=""),
    _word("RULER", "A tool with marks used to measure or draw lines.", "The ruler is on the desk.", "teacher-authored", "measuring tool", ""),
    _word("CHALK", "A soft white stick used for writing on a board.", "The teacher holds chalk.", "teacher-authored", "board writing stick", ""),
    _word("TABLE", "Furniture with a flat top and legs.", "Our books are on the table.", static_hint="flat-top furniture", synonym_hint=""),
    _word("TEAM", "A group of people who work or play together.", "Our team is ready.", static_hint="work group", synonym_hint=""),
)


A1_PACK_1: CorpusPack = CorpusPack(
    pack_id="A1-P01",
    level=Level.A1,
    title="A1 Starter Pack 1",
    version=1,
    blocks=(
        CorpusBlock(
            block_id="A1-P01-B01",
            title="Daily life and tech",
            theme="Daily life & tech",
            order=1,
            description="Everyday objects and simple tech words for daily use.",
            words=_DAILY_LIFE_WORDS,
        ),
        CorpusBlock(
            block_id="A1-P01-B02",
            title="Food and drinks",
            theme="Food",
            order=2,
            description="Common foods and drinks for beginners.",
            words=_FOOD_WORDS,
        ),
        CorpusBlock(
            block_id="A1-P01-B03",
            title="Animals and nature",
            theme="Nature",
            order=3,
            description="Familiar animals, plants, and weather.",
            words=_NATURE_WORDS,
        ),
        CorpusBlock(
            block_id="A1-P01-B04",
            title="People and school",
            theme="School",
            order=4,
            description="People, school objects, and classroom words.",
            words=_SCHOOL_WORDS,
        ),
    ),
)
