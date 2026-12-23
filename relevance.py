"""Conservative bilingual routing for common Olist review topics."""
import re
import unicodedata


def fold(text):
    return ''.join(c for c in unicodedata.normalize('NFKD',text.casefold())
                   if not unicodedata.combining(c))


# The English cues select the topic. Portuguese cues filter retrieved candidates.
RULES = [
    (r'\b(late|delays?|delayed|atras\w*)\b', 'My order arrived late',
     r'\batras(?:ad|ou|o|ar)|fora do prazo|apos o prazo|depois do prazo|demorou (?:muito )?(?:para|pra|a) chegar'),
    (r'\b(damage\w*|broken|quebrad\w*|danific\w*)\b','The product arrived broken or damaged',
     r'quebrad|danific|amassad|rasgad|trincad|avariad|quebrou'),
    (r'\b(fast|quick|early|ahead|faster|rapida|antes do prazo)\b','Fast delivery before the deadline',
     r'rapid|antes (?:do|da)|adiantad|velocidade'),
    (r'\b(missing|never arrived|not arrive|not received|nao receb\w*)\b','I never received the order',
     r'nao (?:receb|cheg|foi entreg)|faltando|faltou|extravi'),
]
DOMAIN = r'\b(deliver\w*|shipp\w*|orders?|purchases?|products?|packages?|packaging|payments?|refunds?|quality|support|sellers?|service|entreg\w*|produto\w*|pedidos?|qualidade|atendimento|vendedor\w*|embalagem)\b'


def route(question):
    q = fold(question)
    for pattern, hint, match in RULES:
        if re.search(pattern,q):
            return hint,match
    if re.search(DOMAIN,q):
        return question,None
    return None,None


def relevant(text, pattern):
    t=fold(text)
    if pattern is None:
        return True
    if re.search(r'\b(nao|sem|nenhum) (?:houve |teve |veio |chegou |esta |estava |foi )?(?:atras|quebrad|danific|avaria|rapid)',t):
        return False
    return bool(re.search(pattern,t))
