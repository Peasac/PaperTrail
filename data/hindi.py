"""Hindi versions of the questions translators handle. Owner: P2 (built by P1). SYNTHETIC ONLY.

Written by us (no NCERT or past-paper text). Applied after the bank is generated, so
it never touches the seeded random streams: the English bank stays byte-identical.

Covered: every fact table and the numeric topics (mole concept, solutions, heredity)
that sit in the translators' blocks. Physics is set and printed in English only in
this demo, so it has no Hindi versions. A question gets Hindi only if every one of
its versions translates; anything unrecognised is left out and reported.
"""

from __future__ import annotations

import re
from typing import Any

# ------------------------------------------------------------------ fact tables

FACT_TEMPLATES: dict[str, tuple[str, str]] = {
    # topic: (forward with {b}, reverse with {a})
    "Elements and symbols": ("किस तत्व का रासायनिक प्रतीक {b} है?", "{a} का रासायनिक प्रतीक क्या है?"),
    "Organic functional groups": (
        "एक यौगिक में {b} क्रियात्मक समूह है। यह किस वर्ग का यौगिक है?",
        "{a} का अभिलाक्षणिक क्रियात्मक समूह कौन-सा है?",
    ),
    "Compounds in daily life": (
        "{b} को सामान्यतः किस नाम से जाना जाता है?",
        "{a} का रासायनिक नाम क्या है?",
    ),
    "Tests for gases": ("एक गैस {b}। यह कौन-सी गैस है?", "{a} की उपस्थिति की पुष्टि किस प्रेक्षण से होती है?"),
    "Cell organelles": (
        "कोशिका का कौन-सा भाग मुख्य रूप से इस कार्य के लिए उत्तरदायी है: {b}?",
        "कोशिका में {a} की मुख्य भूमिका क्या है?",
    ),
    "Hormones": ("{b} द्वारा कौन-सा हॉर्मोन स्रावित होता है?", "कौन-सी ग्रंथि {a} स्रावित करती है?"),
    "Nutrition and vitamins": (
        "किस विटामिन की कमी का परिणाम {b} है?",
        "{a} की कमी से कौन-सा रोग होता है?",
    ),
    "Digestive enzymes": ("कौन-सा एंज़ाइम {b} पर कार्य करता है?", "{a} किस पदार्थ पर कार्य करता है?"),
    "Plant tissues": (
        "कौन-सा पादप ऊतक या संरचना इस कार्य के लिए उत्तरदायी है: {b}?",
        "पौधे में {a} का क्या कार्य है?",
    ),
    "Diseases and their causes": ("{b} से कौन-सा रोग होता है?", "{a} किसके कारण होता है?"),
}

TERMS: dict[str, str] = {
    # elements
    "sodium": "सोडियम",
    "potassium": "पोटैशियम",
    "iron": "लोहा",
    "copper": "ताँबा",
    "silver": "चाँदी",
    "lead": "सीसा",
    "tin": "टिन",
    "mercury": "पारा",
    # functional groups
    "an alcohol": "ऐल्कोहॉल",
    "an aldehyde": "ऐल्डिहाइड",
    "a carboxylic acid": "कार्बोक्सिलिक अम्ल",
    "a ketone": "कीटोन",
    "an ester": "एस्टर",
    "an amine": "ऐमीन",
    ">C=O within the carbon chain": "कार्बन शृंखला के भीतर >C=O",
    "–COO– linking two carbon groups": "दो कार्बन समूहों को जोड़ने वाला –COO–",
    # compounds
    "baking soda": "बेकिंग सोडा",
    "washing soda": "धावन सोडा",
    "bleaching powder": "विरंजक चूर्ण",
    "plaster of Paris": "प्लास्टर ऑफ़ पेरिस",
    "quicklime": "बिना बुझा चूना",
    "slaked lime": "बुझा हुआ चूना",
    "common salt": "साधारण नमक",
    "sodium hydrogen carbonate": "सोडियम हाइड्रोजन कार्बोनेट",
    "sodium carbonate decahydrate": "सोडियम कार्बोनेट डेकाहाइड्रेट",
    "calcium oxychloride": "कैल्सियम ऑक्सीक्लोराइड",
    "calcium sulphate hemihydrate": "कैल्सियम सल्फ़ेट हेमीहाइड्रेट",
    "calcium oxide": "कैल्सियम ऑक्साइड",
    "calcium hydroxide": "कैल्सियम हाइड्रॉक्साइड",
    "sodium chloride": "सोडियम क्लोराइड",
    # gases
    "hydrogen": "हाइड्रोजन",
    "oxygen": "ऑक्सीजन",
    "carbon dioxide": "कार्बन डाइऑक्साइड",
    "ammonia": "अमोनिया",
    "chlorine": "क्लोरीन",
    "burns with a pop sound": "फट-फट की ध्वनि के साथ जलती है",
    "relights a glowing splint": "सुलगती तीली को फिर से जला देती है",
    "turns lime water milky": "चूने के पानी को दूधिया कर देती है",
    "turns moist red litmus blue": "नम लाल लिटमस को नीला कर देती है",
    "bleaches moist litmus paper": "नम लिटमस पत्र का रंग उड़ा देती है",
    # organelles
    "mitochondria": "माइटोकॉन्ड्रिया",
    "ribosomes": "राइबोसोम",
    "chloroplasts": "हरितलवक",
    "the nucleus": "केंद्रक",
    "lysosomes": "लाइसोसोम",
    "the Golgi apparatus": "गॉल्जी उपकरण",
    "smooth endoplasmic reticulum": "चिकनी अंतर्द्रव्यी जालिका",
    "the central vacuole": "केंद्रीय रिक्तिका",
    "aerobic respiration and ATP production": "वायवीय श्वसन और ATP निर्माण",
    "protein synthesis": "प्रोटीन संश्लेषण",
    "photosynthesis": "प्रकाश संश्लेषण",
    "storing the cell's DNA": "कोशिका के DNA का भंडारण",
    "digestion of worn-out cell parts": "घिसे-पिटे कोशिका भागों का पाचन",
    "packaging and secretion of proteins": "प्रोटीनों की पैकेजिंग और स्रावण",
    "lipid synthesis": "लिपिड संश्लेषण",
    "storage and keeping plant cells turgid": "भंडारण और पादप कोशिकाओं को स्फीत बनाए रखना",
    # hormones
    "insulin": "इंसुलिन",
    "thyroxine": "थायरॉक्सिन",
    "adrenaline": "एड्रीनलिन",
    "growth hormone": "वृद्धि हॉर्मोन",
    "melatonin": "मेलाटोनिन",
    "testosterone": "टेस्टोस्टेरॉन",
    "oestrogen": "एस्ट्रोजन",
    "the pancreas": "अग्न्याशय",
    "the thyroid gland": "थायरॉइड ग्रंथि",
    "the adrenal glands": "अधिवृक्क ग्रंथियाँ",
    "the pituitary gland": "पीयूष ग्रंथि",
    "the pineal gland": "पीनियल ग्रंथि",
    "the testes": "वृषण",
    "the ovaries": "अंडाशय",
    # vitamins
    "vitamin A": "विटामिन A",
    "vitamin B1": "विटामिन B1",
    "vitamin C": "विटामिन C",
    "vitamin D": "विटामिन D",
    "vitamin K": "विटामिन K",
    "vitamin B12": "विटामिन B12",
    "night blindness": "रतौंधी",
    "beriberi": "बेरी-बेरी",
    "scurvy": "स्कर्वी",
    "rickets": "रिकेट्स",
    "poor blood clotting": "रक्त का ठीक से न जमना",
    "pernicious anaemia": "प्रणाशी रक्ताल्पता",
    # enzymes
    "salivary amylase": "लार ऐमिलेज़",
    "pepsin": "पेप्सिन",
    "lipase": "लाइपेज़",
    "trypsin": "ट्रिप्सिन",
    "maltase": "माल्टेज़",
    "lactase": "लैक्टेज़",
    "starch": "मंड",
    "proteins in the stomach": "आमाशय में प्रोटीन",
    "fats": "वसा",
    "proteins in the small intestine": "छोटी आँत में प्रोटीन",
    "maltose": "माल्टोज़",
    "lactose": "लैक्टोज़",
    # plant tissues
    "xylem": "जाइलम",
    "phloem": "फ्लोएम",
    "stomata": "रंध्र",
    "root hairs": "मूल रोम",
    "apical meristem": "शीर्षस्थ विभज्योतक",
    "vascular cambium": "संवहनी एधा",
    "carrying water and minerals up from the roots": "जड़ों से जल और खनिजों को ऊपर ले जाना",
    "carrying food made in the leaves": "पत्तियों में बने भोजन को ले जाना",
    "exchange of gases in leaves": "पत्तियों में गैसों का आदान-प्रदान",
    "absorbing water from the soil": "मिट्टी से जल का अवशोषण",
    "growth in length at shoot and root tips": "प्ररोह और जड़ के शीर्ष पर लंबाई में वृद्धि",
    "growth in thickness of stems": "तनों की मोटाई में वृद्धि",
    # diseases
    "malaria": "मलेरिया",
    "tuberculosis": "क्षयरोग",
    "typhoid": "टाइफ़ाइड",
    "influenza": "इन्फ़्लुएंज़ा",
    "ringworm": "दाद",
    "filariasis": "फ़ाइलेरिया",
    "Plasmodium, a protozoan": "प्लाज़्मोडियम, एक प्रोटोज़ोआ",
    "Mycobacterium, a bacterium": "माइकोबैक्टीरियम, एक जीवाणु",
    "Salmonella typhi, a bacterium": "साल्मोनेला टाइफ़ी, एक जीवाणु",
    "a virus": "एक विषाणु",
    "a fungus": "एक कवक",
    "Wuchereria, a roundworm": "वुचेरेरिया, एक गोलकृमि",
}


def _cap(s: str) -> str:
    return s[0].upper() + s[1:] if s else s


def _fact(topic: str, rows: list[tuple[str, str]], forward_en: str, reverse_en: str, v: dict[str, Any]) -> dict[str, Any] | None:
    tpl = FACT_TEMPLATES.get(topic)
    if tpl is None:
        return None
    # find which row and direction produced this English text
    for a, b in rows:
        for direction, en, slot, value in (("f", forward_en, "b", b), ("r", reverse_en, "a", a)):
            if _cap(en.format(**{slot: value})) != v["text"]:
                continue
            if any(_lookup(o) is None for o in v["options"]):
                return None
            hi_tpl = tpl[0] if direction == "f" else tpl[1]
            return {
                "text": hi_tpl.format(**{slot: TERMS.get(value, value)}),
                "options": [_lookup(o) for o in v["options"]],
            }
    return None


def _lookup(option: str) -> str | None:
    """Options are capitalised table values; symbols and formulas stay as they are."""
    for key, hi in TERMS.items():
        if _cap(key) == option or key == option:
            return hi
    if re.fullmatch(r"[A-Z][a-z]?|[–>A-Za-z0-9₂=()\s-]+", option) and not re.search(r"[a-z]{3,}", option):
        return option  # Na, Fe, –OH, –NH₂ ...
    return None


# ------------------------------------------------------------------ numeric forms

CONTEXTS = {
    "a sample": "एक नमूने",
    "a beaker": "एक बीकर",
    "a flask": "एक फ्लास्क",
    "a test tube": "एक परखनली",
    "a lab": "एक प्रयोगशाला",
    "a hospital lab": "एक अस्पताल की प्रयोगशाला",
    "a school lab": "एक विद्यालय की प्रयोगशाला",
    "a water plant": "एक जल संयंत्र",
    "pea plants": "मटर के पौधों",
    "garden plants": "बगीचे के पौधों",
    "seedlings": "नवोद्भिद पौधों",
    "test crosses": "परीक्षार्थ संकरण के पौधों",
    "a fertiliser plant": "एक उर्वरक संयंत्र",
    "a lab analysis": "एक प्रयोगशाला विश्लेषण",
    "a quality check": "एक गुणवत्ता जाँच",
    "an exam practical": "एक परीक्षा प्रायोगिक",
    "A radioactive isotope": "एक रेडियोधर्मी समस्थानिक",
    "A tracer sample": "एक अनुरेखक नमूने",
    "A medical isotope": "एक चिकित्सीय समस्थानिक",
    "A rock sample": "एक चट्टान के नमूने",
}
ELEMENTS_HI = {"nitrogen": "नाइट्रोजन", "oxygen": "ऑक्सीजन", "hydrogen": "हाइड्रोजन", "carbon": "कार्बन",
               "sodium": "सोडियम", "calcium": "कैल्सियम", "sulphur": "सल्फ़र", "chlorine": "क्लोरीन"}
N = r"([\d.]+(?: × 10\^-?\d+)?)"
C = r"(.+?)"
NUMERIC: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(rf"How many moles are present in {N} g of (\S+) in {C}\? \(Molar mass = {N} g/mol\)"),
        "{c} में रखे {n0} g {f1} में कितने मोल हैं? (मोलर द्रव्यमान = {n3} g/mol)",
    ),
    (
        re.compile(rf"What is the mass of {N} mol of (\S+) in {C}\? \(Molar mass = {N} g/mol\)"),
        "{c} में रखे {n0} मोल {f1} का द्रव्यमान कितना है? (मोलर द्रव्यमान = {n3} g/mol)",
    ),
    (
        re.compile(rf"How many molecules are there in {N} mol of a gas in {C}\? \(Avogadro constant = 6\.022 × 10\^23 per mol\)"),
        "{c} में किसी गैस के {n0} मोल में कितने अणु हैं? (आवोगाद्रो स्थिरांक = 6.022 × 10^23 प्रति मोल)",
    ),
    (
        re.compile(rf"In {C}, {N} g of NaOH \(molar mass 40 g/mol\) is dissolved to make {N} mL of solution\. What is its molarity\?"),
        "{c} में {n1} g NaOH (मोलर द्रव्यमान 40 g/mol) घोलकर {n2} mL विलयन बनाया जाता है। इसकी मोलरता क्या है?",
    ),
    (
        re.compile(rf"In {C}, what mass of NaCl \(molar mass 58\.5 g/mol\) is needed to make {N} mL of a {N} M solution\?"),
        "{c} में {n1} mL, {n2} M विलयन बनाने के लिए NaCl (मोलर द्रव्यमान 58.5 g/mol) का कितना द्रव्यमान चाहिए?",
    ),
    (
        re.compile(rf"In {C}, {N} mL of {N} M acid is diluted to {N} M\. What is the final volume\?"),
        "{c} में {n2} M अम्ल के {n1} mL को तनु करके {n3} M किया जाता है। अंतिम आयतन कितना है?",
    ),
    (
        re.compile(rf"In {C}, {N} mL of {N} M solution is made up to {N} mL with water\. What is the new molarity\?"),
        "{c} में {n2} M विलयन के {n1} mL को जल मिलाकर {n3} mL किया जाता है। नई मोलरता क्या है?",
    ),
    (
        re.compile(rf"Two heterozygous tall {C} \(Tt × Tt\) produce {N} offspring\. About how many are expected to be dwarf\?"),
        "दो विषमयुग्मजी लंबे {c} (Tt × Tt) से {n1} संतानें उत्पन्न होती हैं। लगभग कितनी बौनी होने की आशा है?",
    ),
    (
        re.compile(rf"A cross between two heterozygous {C} \(Tt × Tt\) gives {N} offspring\. About how many are expected to show the dominant trait\?"),
        "दो विषमयुग्मजी {c} (Tt × Tt) के संकरण से {n1} संतानें मिलती हैं। लगभग कितनी में प्रभावी लक्षण दिखने की आशा है?",
    ),
    (
        re.compile(rf"In a dihybrid cross between two double-heterozygous {C} \(RrYy × RrYy\), {N} offspring are produced\. About how many show both recessive traits\?"),
        "दो द्विविषमयुग्मजी {c} (RrYy × RrYy) के द्विसंकर संकरण में {n1} संतानें उत्पन्न होती हैं। लगभग कितनी में दोनों अप्रभावी लक्षण दिखते हैं?",
    ),
]
NUMERIC += [
    (
        re.compile(rf"In {C}, what is the percentage by mass of (\w+) in (\S+)\? \(Molar mass = {N} g/mol\)"),
        "{c} में, {e2} में {e1} का द्रव्यमान प्रतिशत कितना है? (मोलर द्रव्यमान = {n3} g/mol)",
    ),
    (
        re.compile(rf"In {C}, how many grams of (\w+) are there in {N} g of (\S+)\? \(Molar mass = {N} g/mol\)"),
        "{c} में, {n2} g {f3} में {e1} कितने ग्राम है? (मोलर द्रव्यमान = {n4} g/mol)",
    ),
    (
        re.compile(rf"{C} has a half-life of {N} days\. If there are {N} g now, how much remains after {N} days\?"),
        "{c} की अर्धायु {n1} दिन है। यदि अभी {n2} g है, तो {n3} दिन बाद कितना शेष रहेगा?",
    ),
    (
        re.compile(rf"{C} has a half-life of {N} hours\. How long until only 1/(\d+) of it is left\?"),
        "{c} की अर्धायु {n1} घंटे है। इसका केवल 1/{n2} भाग शेष रहने में कितना समय लगेगा?",
    ),
]
UNITS = {"mol": "मोल", "g": "g", "mL": "mL", "M": "M", "molecules": "अणु", "plants": "पौधे", "%": "%", "hours": "घंटे", "h": "घंटे", "days": "दिन"}


def _numeric(v: dict[str, Any]) -> dict[str, Any] | None:
    for pat, hi in NUMERIC:
        m = pat.fullmatch(v["text"])
        if not m:
            continue
        groups = m.groups()
        fields: dict[str, str] = {}
        c_hi: str | None = None
        for i, g in enumerate(groups):
            if g in CONTEXTS:
                c_hi = CONTEXTS[g]
            fields[f"n{i}"] = g
            fields[f"f{i}"] = g
            fields[f"e{i}"] = ELEMENTS_HI.get(g, g)
        if c_hi is None:
            return None
        options: list[str] = []
        for o in v["options"]:
            num, _, unit = o.partition(" ")
            if unit and unit not in UNITS:
                return None
            options.append(f"{num} {UNITS.get(unit, unit)}".strip())
        return {"text": hi.format(c=c_hi, **fields), "options": options}
    return None


# ------------------------------------------------------------------ apply


def translate(questions: list[dict[str, Any]], blocks: set[str], qbank: Any) -> tuple[int, list[str]]:
    """Add q["hi"] = [{text, options}, ...] (one per version) to questions in `blocks`.
    Returns (translated count, codes that could not be translated)."""
    tables = {ft.topic: ft for ft in qbank.CHEM_FACTS + qbank.BIO_FACTS}
    done, missed = 0, []
    for q in questions:
        if q.get("block_id") not in blocks or q["subject"] == "Physics":
            continue
        out: list[dict[str, Any]] = []
        for v in q["variants"]:
            ft = tables.get(q["topic"])
            hv = _fact(q["topic"], ft.rows, ft.forward, ft.reverse, v) if ft else _numeric(v)
            if hv is None:
                break
            out.append(hv)
        if len(out) == len(q["variants"]):
            q["hi"] = out
            done += 1
        else:
            missed.append(q["code"])
    return done, missed


def translate_decoys(decoys: list[dict[str, Any]], owners: set[str], qbank: Any) -> tuple[int, list[str]]:
    """Decoys planted in translators' copies get Hindi too (a Hindi leak carries them)."""
    done, missed = 0, []
    for d in decoys:
        if d.get("decoy_owner") not in owners or d["subject"] == "Physics":
            continue
        out = [_numeric(v) for v in d["variants"]]
        if all(out):
            d["hi"] = out
            done += 1
        else:
            missed.append(d.get("code") or d["topic"])
    return done, missed
