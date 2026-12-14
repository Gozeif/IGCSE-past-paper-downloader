"""Past paper websites the program can download from"""
from .dynamicpapers import DynamicPapers

#: every provider, by the name used in settings.txt
PROVIDERS = {provider.name: provider
             for provider in (DynamicPapers(),)}


def get(name):
    """A provider by name"""
    try:
        return PROVIDERS[name.strip().lower()]
    except KeyError:
        raise ValueError("Unknown provider '{}' - choose from: {}".format(
            name, ", ".join(PROVIDERS))) from None
