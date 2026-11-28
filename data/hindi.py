"""Hindi versions of every Physics question type. Owner: P2 (built by P1). SYNTHETIC ONLY.

Written by us (no NCERT or past-paper text). Each English form in qbank.PHYSICS has a
Hindi twin here, keyed by (topic, what it asks). The generator renders the Hindi text
from the same numbers as the English version, so both say exactly the same thing;
options keep their numbers and SI symbols (a few units get Hindi words).

Translators translate every block in this demo, so every question has a Hindi version.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from qbank import fmt


@dataclass(frozen=True)
class C:
    """A context noun: nominative, oblique (before a postposition), gender."""

    n: str
    o: str = ""
    g: str = "m"

    @property
    def obl(self) -> str:
        return self.o or self.n

    @property
    def bare(self) -> str:
        """Oblique, without the article (एक ...)."""
        return self.obl.removeprefix("एक ")


def a(c: C, m: str, f: str) -> str:
    """Pick the masculine or feminine form for this noun."""
    return m if c.g == "m" else f


CTX: dict[str, C] = {
    # motion
    "A car": C("एक कार", g="f"),
    "A cyclist": C("एक साइकिल सवार"),
    "A train": C("एक रेलगाड़ी", g="f"),
    "A scooter": C("एक स्कूटर"),
    # free fall
    "A stone": C("एक पत्थर"),
    "A coin": C("एक सिक्का", "एक सिक्के"),
    "A ball": C("एक गेंद", g="f"),
    "A key": C("एक चाबी", g="f"),
    # laws of motion
    "a trolley": C("एक ट्रॉली", g="f"),
    "a box": C("एक डिब्बा", "एक डिब्बे"),
    "a sledge": C("एक स्लेज", g="f"),
    "a crate": C("एक क्रेट"),
    # momentum
    "A bullet": C("एक गोली", g="f"),
    "A hockey puck": C("एक हॉकी पक"),
    "A cricket ball": C("एक क्रिकेट गेंद", g="f"),
    "A tennis ball": C("एक टेनिस गेंद", g="f"),
    # work and power
    "A labourer": C("एक मज़दूर"),
    "A crane": C("एक क्रेन", g="f"),
    "A pump motor": C("एक पंप मोटर", g="f"),
    "A student": C("एक विद्यार्थी"),
    # energy
    "a runner": C("एक धावक"),
    "a cart": C("एक गाड़ी", g="f"),
    "a scooter": C("एक स्कूटर"),
    "a bowling ball": C("एक बॉलिंग गेंद", g="f"),
    # current
    "a bulb": C("एक बल्ब"),
    "a heater coil": C("एक हीटर कुंडली", g="f"),
    "a resistor": C("एक प्रतिरोधक"),
    "a toaster element": C("एक टोस्टर एलिमेंट"),
    # resistors
    "a circuit board": C("एक सर्किट बोर्ड"),
    "a torch": C("एक टॉर्च", g="f"),
    "a model railway": C("एक मॉडल रेलवे", g="f"),
    "a lab kit": C("एक प्रयोगशाला किट", g="f"),
    # electric power
    "an electric iron": C("एक बिजली की इस्त्री", g="f"),
    "a room heater": C("एक रूम हीटर"),
    "a geyser": C("एक गीज़र"),
    "a mixer": C("एक मिक्सर"),
    # charge
    "a wire": C("एक तार"),
    "a battery circuit": C("एक बैटरी परिपथ"),
    "a filament": C("एक फिलामेंट"),
    "a conductor": C("एक चालक"),
    # heat
    "water": C("जल"),
    "an aluminium block": C("एक ऐलुमिनियम गुटका", "एक ऐलुमिनियम गुटके"),
    "a copper pot": C("एक ताँबे का बर्तन", "एक ताँबे के बर्तन"),
    "cooking oil": C("खाना पकाने का तेल", "खाना पकाने के तेल"),
    # pressure
    "a brick": C("एक ईंट", g="f"),
    "a block of wood": C("लकड़ी का एक गुटका", "लकड़ी के एक गुटके"),
    "a steel cube": C("स्टील का एक घन", "स्टील के एक घन"),
    # waves
    "a guitar string": C("गिटार का एक तार", "गिटार के एक तार"),
    "a sound wave": C("एक ध्वनि तरंग", g="f"),
    "a ripple on a pond": C("तालाब पर एक लहर", g="f"),
    "a radio signal": C("एक रेडियो संकेत"),
    # light
    "crown glass": C("क्राउन काँच"),
    "flint glass": C("फ्लिंट काँच"),
    "acrylic plastic": C("ऐक्रेलिक प्लास्टिक"),
    "optical glass": C("प्रकाशीय काँच"),
    # elasticity
    "A spring": C("एक स्प्रिंग", g="f"),
    "A rubber band": C("एक रबर बैंड"),
    "A steel wire": C("स्टील का एक तार", "स्टील के एक तार"),
    "A coil": C("एक कुंडली", g="f"),
    # moments
    "a see-saw": C("एक सी-सॉ"),
    "a metre rule": C("एक मीटर पैमाना", "एक मीटर पैमाने"),
    "a lever": C("एक उत्तोलक"),
    "a beam": C("एक दंड"),
    # circular motion
    "A satellite": C("एक उपग्रह"),
    "A fairground ride": C("मेले का एक झूला", "मेले के एक झूले"),
    "A cyclist on a track": C("ट्रैक पर एक साइकिल सवार"),
    "A car on a roundabout": C("गोल चक्कर पर एक कार", g="f"),
    # efficiency
    "A motor": C("एक मोटर", g="f"),
    "A pulley system": C("एक घिरनी तंत्र"),
    "An electric kettle": C("एक बिजली की केतली", g="f"),
    "A water pump": C("एक पानी का पंप", "एक पानी के पंप"),
    # gravitation
    "a planet": C("एक ग्रह"),
    "a moon": C("एक चंद्रमा"),
    "a dwarf planet": C("एक बौना ग्रह", "एक बौने ग्रह"),
    "an exoplanet": C("एक बाह्यग्रह"),
    # average speed
    "A bus": C("एक बस", g="f"),
    "A delivery van": C("एक डिलीवरी वैन", g="f"),
    "An athlete": C("एक एथलीट"),
    "A boat": C("एक नाव", g="f"),
}

P = dict[str, float]


def _v(c: C, stem: str) -> str:
    """Present-tense verb agreeing with the noun: _v(c, 'चल') -> चलता / चलती."""
    return stem + a(c, "ता", "ती")


F: dict[tuple[str, str], Callable[[P, C], str]] = {
    # ---------------------------------------------------------------- motion
    ("Motion in a straight line", "distance"): lambda p, c: (
        f"{c.n} विराम से चलकर {fmt(p['t'])} s तक {fmt(p['a'])} m/s² के एकसमान त्वरण से"
        f" {_v(c, 'चल')} है। इस समय में {c.obl} द्वारा तय की गई दूरी कितनी है?"
    ),
    ("Motion in a straight line", "final speed"): lambda p, c: (
        f"{c.n} विराम से {fmt(p['a'])} m/s² के एकसमान त्वरण से चलना शुरू {_v(c, 'कर')} है।"
        f" {fmt(p['t'])} s बाद {c.obl} की चाल कितनी होगी?"
    ),
    ("Motion in a straight line", "acceleration"): lambda p, c: (
        f"{c.n} विराम से {fmt(p['t'])} s में {fmt(p['v'])} m/s की चाल प्राप्त {_v(c, 'कर')} है।"
        f" त्वरण को एकसमान मानते हुए, {c.obl} का त्वरण क्या है?"
    ),
    ("Free fall", "time"): lambda p, c: (
        f"{c.n} {fmt(p['h'])} m की ऊँचाई से {a(c, 'गिराया जाता', 'गिराई जाती')} है।"
        f" g = 10 m/s² लें और वायु प्रतिरोध की उपेक्षा करें।"
        f" ज़मीन तक पहुँचने में {c.obl} को कितना समय लगेगा?"
    ),
    ("Free fall", "impact speed"): lambda p, c: (
        f"{c.n} विराम से {fmt(p['h'])} m मुक्त रूप से {_v(c, 'गिर')} है। g = 10 m/s² लेने पर,"
        f" ज़मीन से टकराने से ठीक पहले {c.obl} की चाल क्या है?"
    ),
    ("Free fall", "height"): lambda p, c: (
        f"एक मीनार से {a(c, 'गिराए गए', 'गिराई गई')} {c.bare} को ज़मीन तक पहुँचने में"
        f" {fmt(p['t'])} s लगते हैं। g = 10 m/s² लें। मीनार कितनी ऊँची है?"
    ),
    # ---------------------------------------------------------------- laws of motion
    ("Laws of motion", "force"): lambda p, c: (
        f"{fmt(p['m'])} kg द्रव्यमान {a(c, 'वाले', 'वाली')} {c.bare} को {fmt(p['a'])} m/s² का त्वरण देने के लिए"
        f" कितने नेट बल की आवश्यकता है?"
    ),
    ("Laws of motion", "acceleration"): lambda p, c: (
        f"{fmt(p['m'])} kg द्रव्यमान {a(c, 'वाले', 'वाली')} {c.bare} पर {fmt(p['F'])} N का नेट बल लगता है।"
        f" उसका त्वरण क्या है?"
    ),
    ("Laws of motion", "mass"): lambda p, c: (
        f"{fmt(p['F'])} N का बल {c.obl} को {fmt(p['a'])} m/s² का त्वरण देता है।"
        f" उसका द्रव्यमान क्या है?"
    ),
    # ---------------------------------------------------------------- momentum
    ("Momentum", "momentum"): lambda p, c: (
        f"{fmt(p['m'])} g द्रव्यमान {a(c, 'वाला', 'वाली')} {c.bare} {fmt(p['v'])} m/s की चाल से"
        f" चल {a(c, 'रहा', 'रही')} है। उसका संवेग क्या है?"
    ),
    ("Momentum", "average force"): lambda p, c: (
        f"{fmt(p['v'])} m/s से चल {a(c, 'रहे', 'रही')} {fmt(p['m'])} g द्रव्यमान {a(c, 'वाले', 'वाली')} {c.bare} को {fmt(p['t'])} s में"
        f" रोक दिया जाता है। उसे रोकने वाला औसत बल कितना है?"
    ),
    ("Momentum", "recoil speed"): lambda p, c: (
        f"{fmt(p['M'])} kg द्रव्यमान की एक बंदूक {fmt(p['m'])} g द्रव्यमान {a(c, 'वाले', 'वाली')}"
        f" {c.bare} को {fmt(p['v'])} m/s की चाल से दागती है। बंदूक की प्रतिक्षेप चाल क्या है?"
    ),
    # ---------------------------------------------------------------- work and power
    ("Work and power", "work"): lambda p, c: (
        f"{c.n} {fmt(p['F'])} N के स्थिर बल से एक भार को बल की दिशा में {fmt(p['d'])} m"
        f" {_v(c, 'धकेल')} है। कितना कार्य किया गया?"
    ),
    ("Work and power", "power"): lambda p, c: (
        f"{c.n} {fmt(p['t'])} s में {fmt(p['W'])} J कार्य {_v(c, 'कर')} है। औसत शक्ति क्या है?"
    ),
    ("Work and power", "power from speed"): lambda p, c: (
        f"{c.n} {fmt(p['F'])} N के प्रतिरोधी बल के विरुद्ध एक भार को {fmt(p['v'])} m/s की स्थिर"
        f" चाल से चलाए {_v(c, 'रख')} है। {c.obl} द्वारा दी जा रही शक्ति कितनी है?"
    ),
    # ---------------------------------------------------------------- energy
    ("Energy", "kinetic energy"): lambda p, c: (
        f"{fmt(p['v'])} m/s से चल {a(c, 'रहे', 'रही')} {fmt(p['m'])} kg द्रव्यमान {a(c, 'वाले', 'वाली')} {c.bare} की गतिज ऊर्जा"
        f" क्या है?"
    ),
    ("Energy", "speed from energy"): lambda p, c: (
        f"{fmt(p['m'])} kg द्रव्यमान {a(c, 'वाले', 'वाली')} {c.bare} की गतिज ऊर्जा {fmt(p['K'])} J है।"
        f" उसकी चाल क्या है?"
    ),
    ("Energy", "potential energy"): lambda p, c: (
        f"{fmt(p['m'])} kg द्रव्यमान {a(c, 'वाले', 'वाली')} {c.bare} को {fmt(p['h'])} m ऊपर उठाने पर उसकी गुरुत्वीय"
        f" स्थितिज ऊर्जा में कितनी वृद्धि होती है? g = 10 m/s² लें।"
    ),
    # ---------------------------------------------------------------- current
    ("Current electricity", "voltage"): lambda p, c: (
        f"{fmt(p['R'])} Ω प्रतिरोध {a(c, 'वाले', 'वाली')} {c.bare} से {fmt(p['I'])} A की धारा बहती है।"
        f" उसके सिरों के बीच विभवांतर कितना है?"
    ),
    ("Current electricity", "current"): lambda p, c: (
        f"{fmt(p['R'])} Ω प्रतिरोध {a(c, 'वाले', 'वाली')} {c.bare} को {fmt(p['V'])} V की आपूर्ति से जोड़ा जाता है।"
        f" कितनी धारा बहेगी?"
    ),
    ("Current electricity", "resistance"): lambda p, c: (
        f"{c.n} {fmt(p['V'])} V की आपूर्ति से {fmt(p['I'])} A धारा {_v(c, 'ले')} है।"
        f" उसका प्रतिरोध क्या है?"
    ),
    ("Combination of resistors", "series total"): lambda p, c: (
        f"{c.obl} में {fmt(p['a'])} Ω, {fmt(p['b'])} Ω और {fmt(p['c'])} Ω के प्रतिरोधक"
        f" श्रेणीक्रम में जुड़े हैं। कुल प्रतिरोध क्या है?"
    ),
    ("Combination of resistors", "parallel pair"): lambda p, c: (
        f"{c.obl} में {fmt(p['a'])} Ω और {fmt(p['b'])} Ω के दो प्रतिरोधक पार्श्वक्रम में जुड़े हैं।"
        f" उनका संयुक्त प्रतिरोध क्या है?"
    ),
    ("Combination of resistors", "series current"): lambda p, c: (
        f"{c.obl} में {fmt(p['V'])} V की एक बैटरी श्रेणीक्रम में जुड़े {fmt(p['a'])} Ω और"
        f" {fmt(p['b'])} Ω के प्रतिरोधकों से धारा भेजती है। कितनी धारा बहती है?"
    ),
    ("Electric power", "power"): lambda p, c: (
        f"{c.n} {fmt(p['V'])} V की आपूर्ति से {fmt(p['I'])} A धारा {_v(c, 'ले')} है।"
        f" उसकी शक्ति कितनी है?"
    ),
    ("Electric power", "power from current"): lambda p, c: (
        f"{c.obl} के {fmt(p['R'])} Ω के एलिमेंट से {fmt(p['I'])} A की धारा बहती है।"
        f" किस दर से ऊष्मा उत्पन्न होती है?"
    ),
    ("Electric power", "energy used"): lambda p, c: (
        f"{fmt(p['P'])} W {a(c, 'का', 'की')} {c.bare} {fmt(p['h'])} घंटे {_v(c, 'चल')} है।"
        f" यह kWh में कितनी विद्युत ऊर्जा खर्च {_v(c, 'कर')} है?"
    ),
    ("Electric charge", "charge"): lambda p, c: (
        f"{c.obl} में {fmt(p['t'])} s तक {fmt(p['I'])} A की स्थिर धारा बहती है।"
        f" किसी बिंदु से कितना आवेश गुज़रता है?"
    ),
    ("Electric charge", "electrons"): lambda p, c: (
        f"{c.obl} से {fmt(p['Q'])} C आवेश बहता है। यह कितने इलेक्ट्रॉनों के बराबर है?"
        f" (एक इलेक्ट्रॉन पर आवेश = 1.6 × 10^-19 C)"
    ),
    ("Electric charge", "time"): lambda p, c: (
        f"{fmt(p['I'])} A धारा {a(c, 'वाले', 'वाली')} {c.bare} से {fmt(p['Q'])} C आवेश गुज़रने में कितना समय लगेगा?"
    ),
    # ---------------------------------------------------------------- heat
    ("Heat", "heat needed"): lambda p, c: (
        f"{fmt(p['m'])} kg {c.bare} का ताप {fmt(p['dT'])} °C बढ़ाने के लिए कितनी ऊष्मा चाहिए?"
        f" (विशिष्ट ऊष्मा धारिता = {fmt(p['c'])} J/kg °C)"
    ),
    ("Heat", "temperature rise"): lambda p, c: (
        f"{fmt(p['c'])} J/kg °C विशिष्ट ऊष्मा धारिता वाले {fmt(p['m'])} kg {c.bare} को"
        f" {fmt(p['Q'])} J ऊष्मा दी जाती है। उसका ताप कितना बढ़ेगा?"
    ),
    ("Heat", "latent heat"): lambda p, c: (
        f"0 °C पर {fmt(p['m'])} kg बर्फ़ को पिघलाने के लिए कितनी ऊष्मा चाहिए?"
        f" (गलन की विशिष्ट गुप्त ऊष्मा = 3.34 × 10^5 J/kg)"
    ),
    # ---------------------------------------------------------------- pressure
    ("Pressure", "pressure"): lambda p, c: (
        f"{fmt(p['F'])} N भार {a(c, 'वाला', 'वाली')} {c.bare} {fmt(p['A'])} m² क्षेत्रफल वाले"
        f" फलक पर {a(c, 'रखा', 'रखी')} है। यह फ़र्श पर कितना दाब {_v(c, 'डाल')} है?"
    ),
    ("Pressure", "liquid pressure"): lambda p, c: (
        f"एक टंकी में {fmt(p['h'])} m की गहराई पर जल के कारण दाब कितना है?"
        f" (जल का घनत्व = 1000 kg/m³, g = 10 m/s²)"
    ),
    ("Pressure", "density"): lambda p, c: (
        f"{c.obl} का द्रव्यमान {fmt(p['m'])} kg और आयतन {fmt(p['V'])} m³ है। उसका घनत्व क्या है?"
    ),
    # ---------------------------------------------------------------- waves
    ("Waves and sound", "wave speed"): lambda p, c: (
        f"{c.obl} की आवृत्ति {fmt(p['f'])} Hz और तरंगदैर्ध्य {fmt(p['l'])} m है।"
        f" उसकी चाल क्या है?"
    ),
    ("Waves and sound", "wavelength"): lambda p, c: (
        f"{c.n} {fmt(p['f'])} Hz आवृत्ति के साथ {fmt(p['v'])} m/s की चाल से {_v(c, 'चल')} है।"
        f" उसकी तरंगदैर्ध्य क्या है?"
    ),
    ("Waves and sound", "echo distance"): lambda p, c: (
        f"एक व्यक्ति को चट्टान से अपनी आवाज़ की प्रतिध्वनि {fmt(p['t'])} s बाद सुनाई देती है।"
        f" यदि ध्वनि की चाल {fmt(p['v'])} m/s है, तो चट्टान कितनी दूर है?"
    ),
    # ---------------------------------------------------------------- light
    ("Light", "speed of light"): lambda p, c: (
        f"{c.obl} का अपवर्तनांक {fmt(p['n'])} है। उसमें प्रकाश की चाल क्या है?"
        f" (निर्वात में प्रकाश की चाल = 3 × 10^8 m/s)"
    ),
    ("Light", "lens power"): lambda p, c: (
        f"चश्मे का एक लेंस {fmt(p['f'])} cm फोकस दूरी का उत्तल लेंस है। उसकी क्षमता क्या है?"
    ),
    ("Light", "focal length"): lambda p, c: (
        f"चश्मे के एक लेंस की क्षमता +{fmt(p['P'])} D है। उसकी फोकस दूरी क्या है?"
    ),
    # ---------------------------------------------------------------- elasticity
    ("Elasticity", "force"): lambda p, c: (
        f"{fmt(p['k'])} N/m स्प्रिंग नियतांक {a(c, 'वाले', 'वाली')} {c.bare} को {fmt(p['x'])} cm खींचा जाता है।"
        f" यह कितना बल लगा {a(c, 'रहा', 'रही')} है?"
    ),
    ("Elasticity", "extension"): lambda p, c: (
        f"{fmt(p['k'])} N/m स्प्रिंग नियतांक {a(c, 'वाले', 'वाली')} {c.bare} पर {fmt(p['F'])} N का भार लटका है।"
        f" इसका खिंचाव कितना होगा?"
    ),
    ("Elasticity", "spring constant"): lambda p, c: (
        f"{c.n} {fmt(p['F'])} N के भार से {fmt(p['x'])} cm खिंच {_v(c, 'जा')} है।"
        f" उसका स्प्रिंग नियतांक क्या है?"
    ),
    # ---------------------------------------------------------------- moments
    ("Turning effect of force", "moment"): lambda p, c: (
        f"{fmt(p['F'])} N का एक बल {c.obl} पर धुरी से {fmt(p['d'])} m दूर समकोण पर लगता है।"
        f" उसका आघूर्ण क्या है?"
    ),
    ("Turning effect of force", "balancing force"): lambda p, c: (
        f"{c.obl} पर {fmt(p['F1'])} N का भार धुरी से {fmt(p['d1'])} m दूर रखा है। दूसरी ओर"
        f" {fmt(p['d2'])} m पर कितना बल इसे संतुलित करेगा?"
    ),
    ("Turning effect of force", "balancing distance"): lambda p, c: (
        f"{c.obl} पर {fmt(p['F1'])} N का बल धुरी से {fmt(p['d1'])} m दूर लगता है। संतुलन के लिए"
        f" दूसरी ओर {fmt(p['F2'])} N का बल कहाँ लगाना होगा?"
    ),
    # ---------------------------------------------------------------- circular motion
    ("Circular motion", "speed"): lambda p, c: (
        f"{c.n} {fmt(p['r'])} m त्रिज्या वाले वृत्त का एक चक्कर {fmt(p['T'])} s में {_v(c, 'लगा')} है।"
        f" उसकी चाल क्या है? (π = 3.14 लें)"
    ),
    ("Circular motion", "centripetal acceleration"): lambda p, c: (
        f"{c.n} {fmt(p['r'])} m त्रिज्या वाले वृत्त में {fmt(p['v'])} m/s की स्थिर चाल से"
        f" {_v(c, 'चल')} है। उसका अभिकेंद्र त्वरण क्या है?"
    ),
    ("Circular motion", "centripetal force"): lambda p, c: (
        f"{fmt(p['m'])} kg द्रव्यमान {a(c, 'वाला', 'वाली')} {c.bare} {fmt(p['r'])} m त्रिज्या"
        f" वाले वृत्त में {fmt(p['v'])} m/s से {_v(c, 'चल')} है। उस पर कितना अभिकेंद्र बल लगता है?"
    ),
    # ---------------------------------------------------------------- efficiency
    ("Efficiency", "efficiency"): lambda p, c: (
        f"{c.n} {fmt(p['i'])} J ऊर्जा {_v(c, 'ले')} है और {fmt(p['o'])} J उपयोगी ऊर्जा"
        f" {_v(c, 'दे')} है। उसकी दक्षता क्या है?"
    ),
    ("Efficiency", "useful output"): lambda p, c: (
        f"{c.n} {fmt(p['e'])}% दक्ष है। यदि यह {fmt(p['i'])} J ऊर्जा {_v(c, 'ले')} है, तो"
        f" कितनी उपयोगी ऊर्जा {a(c, 'देगा', 'देगी')}?"
    ),
    # ---------------------------------------------------------------- gravitation
    ("Gravitation", "weight"): lambda p, c: (
        f"{c.obl} पर गुरुत्वीय त्वरण {fmt(p['g'])} m/s² है। वहाँ {fmt(p['m'])} kg के एक उपकरण"
        f" का भार कितना है?"
    ),
    ("Gravitation", "gravity ratio"): lambda p, c: (
        f"{c.obl} का द्रव्यमान पृथ्वी का {fmt(p['M'])} गुना और त्रिज्या {fmt(p['R'])} गुना है।"
        f" यदि पृथ्वी पर g = 10 m/s² है, तो उसकी सतह पर g कितना है?"
    ),
    # ---------------------------------------------------------------- average speed
    ("Average speed", "average speed"): lambda p, c: (
        f"{c.n} {fmt(p['t'])} घंटे में {fmt(p['d'])} km की दूरी तय {_v(c, 'कर')} है।"
        f" उसकी औसत चाल क्या है?"
    ),
    ("Average speed", "time taken"): lambda p, c: (
        f"{c.n} {fmt(p['v'])} km/h की औसत चाल से {_v(c, 'चल')} है। {fmt(p['d'])} km तय करने में"
        f" कितना समय लगेगा?"
    ),
}

UNITS = {"electrons": "इलेक्ट्रॉन", "h": "घंटे", "hours": "घंटे"}


def option_hi(option: str) -> str:
    num, _, unit = option.partition(" ")
    return f"{num} {UNITS.get(unit, unit)}".strip()


def render(
    topic: str, ask: str, params: dict[str, Any], ctx: str, options: list[str]
) -> dict[str, Any]:
    """The Hindi twin of one rendered English version (same numbers, same option order)."""
    text = F[(topic, ask)](params, CTX[ctx])
    return {"text": text, "options": [option_hi(o) for o in options]}


def check_complete(physics: list[Any]) -> list[str]:
    """Every Physics form and context has a Hindi twin (the generator refuses otherwise)."""
    missing = [f"{t.topic} / {f.ask}" for t in physics for f in t.forms if (t.topic, f.ask) not in F]
    missing += [c for t in physics for c in t.contexts if c not in CTX]
    return missing
