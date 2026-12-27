"""Turn RxNorm descriptions into generic ingredient names.

"24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet" -> "metformin"
Combination products become "a / b" in alphabetical order.
"""
import re

# Products whose description gives only a brand name.
BRANDS = {
    "camila": "norethindrone",
    "errin": "norethindrone",
    "jolivette": "norethindrone",
    "estrostep": "ethinyl estradiol / norethindrone",
    "kyleena": "levonorgestrel",
    "liletta": "levonorgestrel",
    "mirena": "levonorgestrel",
    "levora": "ethinyl estradiol / levonorgestrel",
    "seasonique": "ethinyl estradiol / levonorgestrel",
    "natazia": "dienogest / estradiol",
    "norinyl": "mestranol / norethindrone",
    "nuvaring": "ethinyl estradiol / etonogestrel",
    "ortho tri-cyclen": "ethinyl estradiol / norgestimate",
    "trinessa": "ethinyl estradiol / norgestimate",
    "yaz": "drospirenone / ethinyl estradiol",
    "verzenio": "abemaciclib",
    "pulmozyme": "dornase alfa",
}

SPECIAL = {
    "insulin human isophane": "insulin isophane",
    "regular insulin human": "insulin regular",
    "heparin sodium porcine": "heparin",
    "cyclosporine modified": "cyclosporine",
    "nitrofurantoin macrocrystals": "nitrofurantoin",
    "hyaluronidase-oysk": "hyaluronidase",
    # Here the salt is part of the drug's name.
    "ferrous sulfate": "ferrous sulfate",
    "sodium chloride": "sodium chloride",
}

_NUMBER = r"\d+(?:\.\d+)?"
_LEAD = re.compile(
    rf"^(?:NDA\d+\s+|Abuse-Deterrent\s+|{_NUMBER}\s*(?:HR|ML|ACTUAT)\s+)+", re.I
)
_STRENGTH = re.compile(rf"\s+{_NUMBER}\s*(?:MG|MCG|UG|G|UNT|MEQ|ML|%).*$", re.I)
_FORM = re.compile(r"\s+(?:transdermal|oral|injection|topical|chewable)\b.*$", re.I)
_SALT = re.compile(
    r"\s+(?:hydrochloride|hydrocholoride|hydrobromide|sulfate|acetate|sodium|potassium|"
    r"maleate|succinate|tartrate|bitartrate|propionate|bromide|monohydrate|mesylate)$"
)


def _ingredient(part: str) -> str:
    name = _LEAD.sub("", part.strip())
    name = _FORM.sub("", _STRENGTH.sub("", name))
    name = re.sub(r"\s+", " ", name).strip().lower()
    return SPECIAL.get(name) or _SALT.sub("", name)


def generic_name(description: str) -> str:
    text = re.sub(r"\[.*?\]", " ", description).strip()
    for brand, generic in BRANDS.items():
        if re.match(rf"{re.escape(brand)}\b", text, re.I):
            return generic
    # " / " separates ingredients; a bare "/" does too unless it is in a unit (MG/ML).
    parts = re.split(r"\s+/\s+|(?<=[a-z])/(?=[A-Z])", text)
    names = {_ingredient(p) for p in parts} - {""}
    return " / ".join(sorted(names)) or description.strip().lower()
