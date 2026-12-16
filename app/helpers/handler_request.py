# app/helpers/handler_request.py

from bson import ObjectId


def getQueryParams(request):
    if request.args:
        filters = []
        for key in request.args.keys():
            if key not in ('only', 'limit', 'skip'):
                values = [v for v in request.args.getlist(key) if v != '']
                if values:
                    value = ','.join(values) if len(values) > 1 else values[0]
                    filters.append({"field": key, "value": value})
        return filters
    return []


def parse_state_ids(raw_state):
    """
    Parsea uno o varios IDs de estado (string separado por comas o lista/tupla).
    Devuelve (lista_ObjectId, id_invalido). Si raw_state está vacío devuelve ([], None).
    """
    if not raw_state:
        return [], None
    if isinstance(raw_state, (list, tuple)):
        parts = []
        for item in raw_state:
            if item:
                parts.extend(str(item).split(','))
    else:
        parts = str(raw_state).split(',')

    seen = set()
    oids = []
    for part in parts:
        token = part.strip()
        if not token:
            continue
        if not ObjectId.is_valid(token):
            return None, token
        if token not in seen:
            seen.add(token)
            oids.append(ObjectId(token))
    return oids, None
