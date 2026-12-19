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


_A2_HOME_WORDS: tuple[CorpusWord, ...] = (
    _word("HOUSE", "A building where people live.", "We live in a small house.", static_hint="place to live", synonym_hint="home"),
    _word("ROOM", "A space inside a building with walls.", "My room is bright.", static_hint="space inside a home", synonym_hint=""),
    _word("DOOR", "The part of a room you open to go in or out.", "Please close the door.", static_hint="room entrance", synonym_hint=""),
    _word("KEY", "A small metal object that opens a lock.", "This key opens the door.", "teacher-authored", "lock opener", ""),
    _word("SOFA", "A long soft seat for two or more people.", "The sofa is very comfy.", static_hint="long soft seat", synonym_hint="couch"),
    _word("TABLE", "Furniture with a flat top and legs.", "Dinner is on the table.", static_hint="flat-top furniture", synonym_hint=""),
    _word("CHAIR", "Furniture with a seat and a back for one person.", "Please sit on the chair.", static_hint="seat furniture", synonym_hint="seat"),
    _word("LAMP", "A thing that gives light in a room.", "Turn on the lamp.", "teacher-authored", "room light", ""),
    _word("BED", "Furniture where you sleep at night.", "I go to bed at nine.", static_hint="sleep furniture", synonym_hint=""),
    _word("ROOF", "The top covering of a building.", "The roof is red.", static_hint="top of a house", synonym_hint=""),
    _word("WALL", "A side of a room or building.", "A picture is on the wall.", static_hint="side of a room", synonym_hint=""),
    _word("YARD", "An open area next to a house.", "The kids play in the yard.", static_hint="area by a house", synonym_hint=""),
)


_A2_CITY_WORDS: tuple[CorpusWord, ...] = (
    _word("CITY", "A large town with many people and streets.", "The city is busy.", static_hint="large town", synonym_hint="town"),
    _word("LANE", "A narrow road in a city or town.", "I live on a quiet lane.", static_hint="narrow road", synonym_hint="road"),
    _word("ROAD", "A way for cars, buses, and bikes to travel.", "The road is long.", static_hint="travel way", synonym_hint=""),
    _word("PARK", "A public place with grass and trees.", "We play in the park.", static_hint="green public place", synonym_hint=""),
    _word("SHOP", "A place where you buy things.", "The shop is open.", static_hint="place to buy things", synonym_hint="store"),
    _word("BANK", "A place where people keep money.", "She works at a bank.", static_hint="money place", synonym_hint=""),
    _word("MAP", "A drawing that shows places.", "Use a map to find the place.", static_hint="place drawing", synonym_hint=""),
    _word("BUS", "A large vehicle that carries many people.", "I go to school by bus.", static_hint="big public vehicle", synonym_hint=""),
    _word("CAR", "A vehicle with four wheels.", "The car is new.", static_hint="four-wheel vehicle", synonym_hint=""),
    _word("TRAIN", "A vehicle that travels on rails.", "The train is fast.", static_hint="rail vehicle", synonym_hint=""),
    _word("TRIP", "A short journey to another place.", "We take a trip by bus.", static_hint="short journey", synonym_hint=""),
    _word("CAFE", "A small place where you buy drinks and snacks.", "We meet at the cafe.", "teacher-authored", "coffee place", synonym_hint=""),
)


_A2_FOOD_WORDS: tuple[CorpusWord, ...] = (
    _word("FOOD", "Things people eat to live and grow.", "Good food gives you energy.", static_hint="things we eat", synonym_hint=""),
    _word("APPLE", "A round fruit that can be red or green.", "I eat an apple every day.", static_hint="round fruit", synonym_hint=""),
    _word("BREAD", "A food made from flour and baked in an oven.", "She buys fresh bread.", static_hint="baked food", synonym_hint=""),
    _word("RICE", "Small white grains that you cook and eat.", "Rice is ready.", static_hint="cooked grains", synonym_hint=""),
    _word("MEAT", "Food that comes from animals.", "He does not eat meat.", static_hint="animal food", synonym_hint=""),
    _word("FISH", "An animal that lives in water and can be eaten.", "Fish is good for dinner.", static_hint="water animal food", synonym_hint=""),
    _word("EGG", "A round food with a shell that comes from a bird.", "The egg is hot.", static_hint="breakfast food", synonym_hint=""),
    _word("MILK", "A white drink that comes from cows.", "We have milk for breakfast.", static_hint="white drink", synonym_hint=""),
    _word("JUICE", "A drink made from fruit.", "I like orange juice.", "teacher-authored", "fruit drink", ""),
    _word("SOUP", "A hot liquid food made from vegetables or meat.", "Soup is warm.", static_hint="hot liquid food", synonym_hint=""),
    _word("CAKE", "A sweet food made with flour, eggs, and sugar.", "We eat cake at parties.", static_hint="sweet dessert", synonym_hint=""),
    _word("SALAD", "A cold dish of vegetables, often with leaves.", "We have salad with lunch.", "teacher-authored", "vegetable dish", ""),
)


_A2_PEOPLE_WORDS: tuple[CorpusWord, ...] = (
    _word("PAL", "A person you like and spend time with.", "My pal helps me.", static_hint="close friend", synonym_hint="friend"),
    _word("TEAM", "A group of people who work or play together.", "Our team is ready.", static_hint="group together", synonym_hint=""),
    _word("CHILD", "A young person.", "The child is happy.", static_hint="young person", synonym_hint="kid"),
    _word("AUNT", "The sister of your mother or father.", "My aunt lives near us.", static_hint="parent's sister", synonym_hint=""),
    _word("UNCLE", "The brother of your mother or father.", "My uncle is kind.", static_hint="parent's brother", synonym_hint=""),
    _word("CLASS", "A group of students who learn together.", "Our class is small.", static_hint="student group", synonym_hint=""),
    _word("WORK", "A job or activity you do.", "I go to work at eight.", static_hint="job activity", synonym_hint="job"),
    _word("SMILE", "A happy expression on your face.", "She has a big smile.", static_hint="happy face look", synonym_hint="grin"),
    _word("HELLO", "A word you say when you meet someone.", "Say hello to your friend.", static_hint="greeting word", synonym_hint="hi"),
    _word("GIRL", "A young female person.", "The girl is reading.", static_hint="young female", synonym_hint=""),
    _word("BOY", "A young male person.", "The boy is playing.", static_hint="young male", synonym_hint=""),
    _word("NAME", "The word used to call a person or thing.", "My name is Ana.", static_hint="personal word", synonym_hint=""),
)


A2_PACK_1: CorpusPack = CorpusPack(
    pack_id="A2-P01",
    level=Level.A2,
    title="A2 Starter Pack 1",
    version=1,
    blocks=(
        CorpusBlock(
            block_id="A2-P01-B01",
            title="Home and rooms",
            theme="Home",
            order=1,
            description="Common words for home, rooms, and furniture.",
            words=_A2_HOME_WORDS,
        ),
        CorpusBlock(
            block_id="A2-P01-B02",
            title="City and travel",
            theme="City",
            order=2,
            description="Places and transport words for getting around.",
            words=_A2_CITY_WORDS,
        ),
        CorpusBlock(
            block_id="A2-P01-B03",
            title="Food and meals",
            theme="Food",
            order=3,
            description="Useful food and drink words for everyday meals.",
            words=_A2_FOOD_WORDS,
        ),
        CorpusBlock(
            block_id="A2-P01-B04",
            title="People and school",
            theme="People",
            order=4,
            description="People, family, and school words for daily life.",
            words=_A2_PEOPLE_WORDS,
        ),
    ),
)


_B1_LEARNING_WORDS: tuple[CorpusWord, ...] = (
    _word("PLAN", "A set of actions to reach a goal.", "We made a plan.", static_hint="method"),
    _word("GOAL", "Something you want to reach.", "Her goal is to pass.", static_hint="aim"),
    _word("READ", "To look at words and understand them.", "I read every day.", static_hint="study"),
    _word("WRITE", "To make words with a pen or keyboard.", "She writes a note.", static_hint="note"),
    _word("LEARN", "To gain knowledge or a skill.", "I learn new words.", static_hint="study"),
    _word("TEST", "A short check of what you know.", "We take a test.", static_hint="quiz"),
    _word("NOTE", "A short written message.", "I write a note.", static_hint="memo"),
    _word("TASK", "A piece of work you must do.", "This task is easy.", static_hint="job"),
    _word("PAGE", "One side of a sheet in a book.", "Open page five.", static_hint="sheet"),
    _word("BOOK", "A set of pages you read.", "I read a book.", static_hint="text"),
    _word("WORD", "A unit of language with meaning.", "This word is new.", static_hint="term"),
    _word("MIND", "The part of you that thinks.", "Keep an open mind.", static_hint="brain"),
)


_B1_TRAVEL_WORDS: tuple[CorpusWord, ...] = (
    _word("TRIP", "A short journey.", "We take a trip.", static_hint="journey"),
    _word("TOUR", "A guided visit to places.", "The tour starts at nine.", static_hint="visit"),
    _word("MAP", "A drawing that shows places.", "Use a map.", static_hint="guide"),
    _word("ROAD", "A way for cars to travel.", "The road is long.", static_hint="street"),
    _word("RAIL", "Metal lines that trains use.", "The rail is straight.", static_hint="track"),
    _word("STOP", "A place where a bus halts.", "Get off at the stop.", static_hint="station"),
    _word("FARE", "The price of a trip.", "The fare is five euros.", static_hint="price"),
    _word("PACK", "To put things in a bag.", "I pack my suitcase.", static_hint="bag"),
    _word("WALK", "To move on foot.", "We walk to town.", static_hint="stroll"),
    _word("GATE", "A place where you leave an airport.", "The gate is ready.", static_hint="exit"),
    _word("CITY", "A large town.", "The city is busy.", static_hint="town"),
    _word("BEACH", "A sandy place by the sea.", "We sit on the beach.", static_hint="shore"),
)


_B1_WORK_WORDS: tuple[CorpusWord, ...] = (
    _word("JOB", "A paid work position.", "She has a job.", static_hint="post"),
    _word("TEAM", "A group working together.", "Our team is ready.", static_hint="group"),
    _word("TASK", "A piece of work.", "Finish the task.", static_hint="duty"),
    _word("PLAN", "A method for later.", "We plan the work.", static_hint="scheme"),
    _word("GOAL", "An aim you work toward.", "The goal is clear.", static_hint="target"),
    _word("RATE", "How fast something happens.", "The rate is low.", static_hint="speed"),
    _word("PAY", "Money for work.", "The pay is fair.", static_hint="wage"),
    _word("TALK", "To speak with someone.", "We talk at work.", static_hint="speak"),
    _word("DESK", "A table for work.", "My desk is tidy.", static_hint="table"),
    _word("NOTE", "A short work message.", "I send a note.", static_hint="memo"),
    _word("TIME", "The hours of a day.", "Time is short.", static_hint="hour"),
    _word("SKILL", "An ability you learn.", "This skill is useful.", static_hint="talent"),
)


_B1_HEALTH_WORDS: tuple[CorpusWord, ...] = (
    _word("WELL", "In good health.", "I feel well.", static_hint="healthy"),
    _word("SLEEP", "To rest at night.", "I sleep eight hours.", static_hint="rest"),
    _word("WALK", "To move on foot.", "A short walk helps.", static_hint="stroll"),
    _word("FOOD", "Things people eat.", "Good food gives energy.", static_hint="meal"),
    _word("WATER", "A clear drink.", "Drink water.", static_hint="liquid"),
    _word("FRUIT", "A sweet food from a plant.", "Fruit is good for you.", static_hint="produce"),
    _word("BREAD", "A baked food.", "I eat bread.", static_hint="loaf"),
    _word("MILK", "A white drink.", "We drink milk.", static_hint="drink"),
    _word("HEART", "The organ that pumps blood.", "My heart beats fast.", static_hint="pump"),
    _word("PAIN", "An uncomfortable feeling.", "I feel a pain.", static_hint="ache"),
    _word("CARE", "To look after someone.", "We care for family.", static_hint="help"),
    _word("REST", "To relax or sleep.", "Take a rest.", static_hint="break"),
)


B1_PACK_1: CorpusPack = CorpusPack(
    pack_id="B1-P01",
    level=Level.B1,
    title="B1 Starter Pack 1",
    version=1,
    blocks=(
        CorpusBlock(
            block_id="B1-P01-B01",
            title="Learning",
            theme="Study",
            order=1,
            description="Study and learning words for daily practice.",
            words=_B1_LEARNING_WORDS,
        ),
        CorpusBlock(
            block_id="B1-P01-B02",
            title="Travel",
            theme="Places",
            order=2,
            description="Places and simple words for travel.",
            words=_B1_TRAVEL_WORDS,
        ),
        CorpusBlock(
            block_id="B1-P01-B03",
            title="Work",
            theme="Jobs",
            order=3,
            description="Work and workplace words.",
            words=_B1_WORK_WORDS,
        ),
        CorpusBlock(
            block_id="B1-P01-B04",
            title="Health",
            theme="Life",
            order=4,
            description="Health and everyday wellbeing words.",
            words=_B1_HEALTH_WORDS,
        ),
    ),
)


_B2_WORK_GOALS_WORDS: tuple[CorpusWord, ...] = (
    _word("AIM", "A goal you want to reach.", "Our aim is clear.", static_hint="goal"),
    _word("PLAN", "A set of actions for later.", "We made a plan.", static_hint="scheme"),
    _word("TASK", "A piece of work you must do.", "Finish the task.", static_hint="duty"),
    _word("GOAL", "Something you want to reach.", "Her goal is to pass.", static_hint="target"),
    _word("RATE", "How fast something happens.", "The rate is low.", static_hint="speed"),
    _word("PAY", "Money for work.", "The pay is fair.", static_hint="wage"),
    _word("TEAM", "A group working together.", "Our team is ready.", static_hint="group"),
    _word("DESK", "A table for work.", "My desk is tidy.", static_hint="table"),
    _word("TIME", "The hours of a day.", "Time is short.", static_hint="hour"),
    _word("NOTE", "A short work message.", "I send a note.", static_hint="memo"),
    _word("SKILL", "An ability you learn.", "This skill is useful.", static_hint="talent"),
    _word("GOOD", "Of high quality.", "This is a good idea.", static_hint="fine"),
)


_B2_OPINIONS_WORDS: tuple[CorpusWord, ...] = (
    _word("FACT", "A thing that is true.", "Check the fact.", static_hint="truth"),
    _word("VIEW", "A way of thinking about something.", "In my view, it works.", static_hint="opinion"),
    _word("IDEA", "A thought or plan.", "That is a good idea.", static_hint="notion"),
    _word("NOTE", "A short written message.", "I write a note.", static_hint="memo"),
    _word("RATE", "To judge the value of something.", "We rate the idea.", static_hint="judge"),
    _word("PLAN", "A method for later.", "We plan the change.", static_hint="scheme"),
    _word("TEST", "To check something carefully.", "We test the plan.", static_hint="check"),
    _word("WORD", "A unit of language with meaning.", "This word is new.", static_hint="term"),
    _word("MIND", "The part of you that thinks.", "Keep an open mind.", static_hint="brain"),
    _word("BOOK", "A set of pages you read.", "I read a book.", static_hint="text"),
    _word("PAGE", "One side of a sheet in a book.", "Open page five.", static_hint="sheet"),
    _word("TEAM", "A group working together.", "Our team is ready.", static_hint="group"),
)


_B2_EXPERIENCE_WORDS: tuple[CorpusWord, ...] = (
    _word("LEARN", "To gain knowledge or a skill.", "I learn new words.", static_hint="study"),
    _word("READ", "To understand written words.", "I read every day.", static_hint="study"),
    _word("WRITE", "To make words with a pen or keyboard.", "She writes a note.", static_hint="note"),
    _word("TEST", "A short check of what you know.", "We take a test.", static_hint="quiz"),
    _word("NOTE", "A short written message.", "I write a note.", static_hint="memo"),
    _word("TASK", "A piece of work you must do.", "This task is easy.", static_hint="job"),
    _word("PAGE", "One side of a sheet in a book.", "Open page five.", static_hint="sheet"),
    _word("BOOK", "A set of pages you read.", "I read a book.", static_hint="text"),
    _word("WORD", "A unit of language with meaning.", "This word is new.", static_hint="term"),
    _word("MIND", "The part of you that thinks.", "Keep an open mind.", static_hint="brain"),
    _word("TIME", "The hours of a day.", "Time is short.", static_hint="hour"),
    _word("GOOD", "Of high quality.", "This is a good idea.", static_hint="fine"),
)


_B2_CHALLENGES_WORDS: tuple[CorpusWord, ...] = (
    _word("TASK", "A piece of work you must do.", "This task is easy.", static_hint="duty"),
    _word("GOAL", "Something you want to reach.", "Her goal is to pass.", static_hint="target"),
    _word("RATE", "How fast something happens.", "The rate is low.", static_hint="speed"),
    _word("PAY", "Money for work.", "The pay is fair.", static_hint="wage"),
    _word("TEAM", "A group working together.", "Our team is ready.", static_hint="group"),
    _word("DESK", "A table for work.", "My desk is tidy.", static_hint="table"),
    _word("TIME", "The hours of a day.", "Time is short.", static_hint="hour"),
    _word("NOTE", "A short work message.", "I send a note.", static_hint="memo"),
    _word("SKILL", "An ability you learn.", "This skill is useful.", static_hint="talent"),
    _word("PLAN", "A set of actions for later.", "We made a plan.", static_hint="scheme"),
    _word("TEST", "A short check of what you know.", "We take a test.", static_hint="quiz"),
    _word("GOOD", "Of high quality.", "This is a good idea.", static_hint="fine"),
)


B2_PACK_1: CorpusPack = CorpusPack(
    pack_id="B2-P01",
    level=Level.B2,
    title="B2 Starter Pack 1",
    version=1,
    blocks=(
        CorpusBlock(
            block_id="B2-P01-B01",
            title="Work goals",
            theme="Goals",
            order=1,
            description="Goals, plans, and work words.",
            words=_B2_WORK_GOALS_WORDS,
        ),
        CorpusBlock(
            block_id="B2-P01-B02",
            title="Opinions",
            theme="Ideas",
            order=2,
            description="Words for opinions and decisions.",
            words=_B2_OPINIONS_WORDS,
        ),
        CorpusBlock(
            block_id="B2-P01-B03",
            title="Experience",
            theme="Life",
            order=3,
            description="Experience, learning, and growth words.",
            words=_B2_EXPERIENCE_WORDS,
        ),
        CorpusBlock(
            block_id="B2-P01-B04",
            title="Challenges",
            theme="Work",
            order=4,
            description="Challenge and improvement words.",
            words=_B2_CHALLENGES_WORDS,
        ),
    ),
)


_C1_PRECISE_LANGUAGE_WORDS: tuple[CorpusWord, ...] = (
    _word("PLAIN", "Clear and simple to understand.", "The plain answer helped.", static_hint="clear"),
    _word("BRIEF", "Short and to the point.", "Keep the report brief.", static_hint="short"),
    _word("EXACT", "Completely accurate.", "The exact time is nine.", static_hint="precise"),
    _word("SHARP", "Very intelligent or quick to notice.", "She has a sharp mind.", static_hint="keen"),
    _word("CLEAR", "Easy to understand.", "His explanation was clear.", static_hint="plain"),
    _word("TERM", "A word or expression with a meaning.", "This legal term is hard.", static_hint="word"),
    _word("TONE", "The attitude expressed in writing or speech.", "Her tone was calm.", static_hint="manner"),
    _word("STYLE", "A particular way of writing or speaking.", "His style is direct.", static_hint="form"),
    _word("VOICE", "The sound made when speaking.", "She has a clear voice.", static_hint="sound"),
    _word("SENSE", "A meaning of a word or phrase.", "That word has two senses.", static_hint="meaning"),
    _word("POINT", "An idea or opinion in a discussion.", "He made a good point.", static_hint="idea"),
    _word("WORD", "A single unit of language.", "Choose the right word.", static_hint="term"),
)


_C1_ABSTRACT_THOUGHT_WORDS: tuple[CorpusWord, ...] = (
    _word("THINK", "To use your mind to form ideas.", "I think carefully.", static_hint="reason"),
    _word("MIND", "The part of you that thinks.", "Keep an open mind.", static_hint="brain"),
    _word("IDEA", "A thought or plan.", "That is a good idea.", static_hint="notion"),
    _word("VIEW", "A way of thinking about something.", "In my view, it works.", static_hint="opinion"),
    _word("FACT", "A thing that is true.", "Check the fact.", static_hint="truth"),
    _word("RISK", "The chance of something bad happening.", "The risk is small.", static_hint="danger"),
    _word("SCOPE", "The range of a subject or activity.", "The scope is wide.", static_hint="range"),
    _word("EDGE", "A sharp or advanced advantage.", "She has an edge in the debate.", static_hint="advantage"),
    _word("CORE", "The most important part.", "The core issue is trust.", static_hint="center"),
    _word("ROOT", "The basic cause of something.", "We found the root of the problem.", static_hint="cause"),
    _word("SHIFT", "A change in position or opinion.", "There was a shift in the debate.", static_hint="change"),
    _word("VALUE", "The importance or worth of something.", "The value is clear.", static_hint="worth"),
)


_C1_SUBTLE_MEANING_WORDS: tuple[CorpusWord, ...] = (
    _word("HINT", "A small sign or suggestion.", "The hint was enough.", static_hint="clue"),
    _word("CLUE", "A piece of information that helps answer.", "The clue was useful.", static_hint="hint"),
    _word("SIGN", "A mark or event that shows something.", "A sign of change.", static_hint="indicator"),
    _word("MARK", "A visible sign.", "The mark is clear.", static_hint="trace"),
    _word("WAVE", "A hand movement to greet someone.", "She gave a wave.", static_hint="gesture"),
    _word("TONE", "The attitude in speech or writing.", "His tone was formal.", static_hint="manner"),
    _word("MOOD", "The feeling in a room or text.", "The mood was tense.", static_hint="atmosphere"),
    _word("AIR", "A feeling or quality around someone.", "There was an air of calm.", static_hint="feeling"),
    _word("FACE", "To deal with a difficult situation.", "We face the problem.", static_hint="confront"),
    _word("EASE", "Comfort and lack of difficulty.", "She spoke with ease.", static_hint="comfort"),
    _word("GRACE", "A simple, elegant quality.", "He handled it with grace.", static_hint="poise"),
    _word("WIT", "Clever and quick intelligence.", "Her wit is sharp.", static_hint="humour"),
)


_C1_ADVANCED_WORK_WORDS: tuple[CorpusWord, ...] = (
    _word("LEAD", "To guide a group.", "She leads the team.", static_hint="guide"),
    _word("PLAN", "A detailed method for later.", "We plan the work.", static_hint="scheme"),
    _word("GOAL", "A target you work toward.", "The goal is clear.", static_hint="aim"),
    _word("RATE", "How fast something happens.", "The rate is low.", static_hint="speed"),
    _word("PAY", "Money for work.", "The pay is fair.", static_hint="wage"),
    _word("TEAM", "A group working together.", "Our team is ready.", static_hint="group"),
    _word("TASK", "A piece of work you must do.", "Finish the task.", static_hint="duty"),
    _word("ROLE", "The part someone plays in a group.", "Her role is clear.", static_hint="position"),
    _word("RULE", "An official instruction.", "Follow the rule.", static_hint="regulation"),
    _word("CODE", "A set of written rules.", "The code is strict.", static_hint="rules"),
    _word("GOOD", "Of high quality.", "This is a good result.", static_hint="fine"),
    _word("FAIR", "Treating people equally.", "The decision was fair.", static_hint="just"),
)


C1_PACK_1: CorpusPack = CorpusPack(
    pack_id="C1-P01",
    level=Level.C1,
    title="C1 Starter Pack 1",
    version=1,
    blocks=(
        CorpusBlock(
            block_id="C1-P01-B01",
            title="Precise language",
            theme="Language",
            order=1,
            description="Precise and careful language words.",
            words=_C1_PRECISE_LANGUAGE_WORDS,
        ),
        CorpusBlock(
            block_id="C1-P01-B02",
            title="Abstract thought",
            theme="Ideas",
            order=2,
            description="Words for ideas and careful thought.",
            words=_C1_ABSTRACT_THOUGHT_WORDS,
        ),
        CorpusBlock(
            block_id="C1-P01-B03",
            title="Subtle meaning",
            theme="Language",
            order=3,
            description="Words for nuance and interpretation.",
            words=_C1_SUBTLE_MEANING_WORDS,
        ),
        CorpusBlock(
            block_id="C1-P01-B04",
            title="Advanced work",
            theme="Work",
            order=4,
            description="Advanced work and responsibility words.",
            words=_C1_ADVANCED_WORK_WORDS,
        ),
    ),
)
