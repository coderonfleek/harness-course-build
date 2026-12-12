"""Tool registry: stores tools, generates schemas, dispatches calls."""

# dataclass permette di generare automaticamente il costruttore di una classe.
from dataclasses import dataclass

# Any indica un tipo generico, Callable indica un oggetto invocabile (es. una funzione).
from typing import Any, Callable

# TypeAdapter permette di generare JSON Schema a partire dai tipi Python.
from pydantic import TypeAdapter

# inspect permette di ispezionare funzioni, parametri e documentazione.
import inspect


# Definisce la struttura dati che rappresenta un singolo tool.
# Il decoratore @dataclass genera automaticamente il costruttore della classe.
@dataclass
class Tool:
    """A registered tool — wraps a Python function with its metadata."""

    # Nome del tool attraverso il quale il LLM può richiederne l'esecuzione.
    name: str

    # Descrizione della funzionalità del tool, comunicata al LLM.
    description: str

    # Riferimento alla funzione Python che implementa il tool.
    function: Callable

    # JSON Schema che descrive i parametri accettati dalla funzione.
    schema: dict


# Classe responsabile della registrazione, esposizione ed esecuzione dei tool.
# Rappresenta il catalogo centralizzato degli strumenti disponibili nell'harness.
class ToolRegistry:
    """Holds tools, exposes their schemas, dispatches incoming calls."""

    # Costruttore della classe, eseguito alla creazione di una nuova istanza.
    def __init__(self) -> None:

        # Inizializza un dizionario vuoto in cui memorizzare i tool.
        # La chiave è il nome del tool, il valore è un oggetto della classe Tool.
        # L'indicizzazione per nome consente una ricerca con complessità media O(1).
        self._tools: dict[str, Tool] = {}

    # Registra un nuovo tool all'interno del registry.
    def register(self, tool: Tool) -> None:

        # Utilizza il nome del tool come chiave del dizionario.
        # Se viene registrato due volte un tool con lo stesso nome,
        # l'ultima registrazione sovrascrive quella precedente (last-write-wins).
        self._tools[tool.name] = tool

    # Restituisce gli schemi di tutti i tool registrati, da comunicare al LLM.
    def get_schemas(self) -> list[dict]:
        """Return the list of tool schemas in the OpenAI tools= format."""

        # Inserisce lo schema di ciascun tool nella struttura richiesta
        # dalle API OpenAI Chat Completions per il function calling.
        # Il LLM riceve nome, descrizione e parametri, non il codice della funzione.
        return [
            {
                # Specifica che il tool è di tipo funzione.
                "type": "function",
                "function": {
                    # Nome della funzione disponibile al LLM.
                    "name": t.name,

                    # Descrizione che aiuta il LLM a capire quando utilizzare il tool.
                    "description": t.description,

                    # JSON Schema che descrive gli argomenti accettati dal tool.
                    "parameters": t.schema,
                },
            }

            # List comprehension: scorre tutti i tool registrati
            # e costruisce una lista contenente i rispettivi schemi.
            for t in self._tools.values()
        ]

    # Esegue il tool richiesto dal LLM, passandogli gli argomenti ricevuti.
    # Il termine dispatch indica l'instradamento della richiesta
    # verso la funzione Python appropriata.
    def dispatch(self, name: str, arguments: dict[str, Any]) -> str:
        """Call the named tool with the given arguments. Returns its string output."""

        # Verifica che il tool richiesto sia effettivamente registrato.
        # Se non esiste, restituisce un messaggio di errore che il LLM
        # può interpretare per correggere la propria richiesta.
        if name not in self._tools:
            return f"error: unknown tool '{name}'"

        # Esegue il tool all'interno di un blocco try/except.
        # In questo modo un errore durante l'esecuzione non interrompe
        # necessariamente il conversation loop dell'agente.
        # Il LLM può ricevere il messaggio di errore e decidere come procedere.
        try:
            # Recupera dal registry la funzione associata al nome del tool.
            # L'operatore ** scompone il dizionario arguments in argomenti nominati.
            # Esempio: {"a": 5, "b": 3} diventa function(a=5, b=3).
            result = self._tools[name].function(**arguments)

            # Converte il risultato in una stringa, che l'harness
            # potrà successivamente comunicare al LLM.
            return str(result)

        # Intercetta le eccezioni generate durante l'esecuzione del tool.
        except Exception as e:

            # Restituisce il tipo di eccezione e il relativo messaggio.
            # Esempio: "error: FileNotFoundError: file not found".
            return f"error: {type(e).__name__}: {e}"


# Crea l'istanza globale del ToolRegistry.
# Viene inizializzata quando il modulo viene importato.
# Gli altri componenti dell'harness possono importare questa stessa istanza
# per accedere al catalogo condiviso dei tool.
registry = ToolRegistry()


# Definisce il decoratore @tool, utilizzato per registrare automaticamente
# una funzione Python come strumento disponibile nell'harness.
# Il decoratore viene eseguito quando Python definisce la funzione decorata.
def tool(func: Callable) -> Callable:
    """
    Decorator: register a function as a tool.

    Reads the function's name, docstring, and type-hinted parameters
    to build the OpenAI tool schema. Adds it to the global registry.
    """
    # Step 1: estrae automaticamente i metadati dalla funzione ricevuta.

    # __name__ restituisce il nome originale della funzione Python.
    name = func.__name__

    # getdoc() recupera la docstring della funzione, utilizzata come
    # descrizione del tool per il LLM.
    # Se la docstring non esiste, viene utilizzata una stringa vuota.
    description = inspect.getdoc(func) or ""

    # Step 2: genera il JSON Schema dei parametri della funzione tramite Pydantic.
    # TypeAdapter analizza la firma della funzione (introspection),
    # estraendo nomi, tipi ed eventuali valori predefiniti dei parametri.
    # Il JSON Schema comunica al LLM quali argomenti deve fornire.
    # La generazione dello schema non implica una validazione automatica
    # degli argomenti durante la successiva esecuzione del dispatch.
    schema = TypeAdapter(func).json_schema()

    # Step 3: crea un oggetto Tool contenente i metadati, lo schema
    # e il riferimento alla funzione originale.
    # L'oggetto viene quindi registrato nel ToolRegistry globale.
    registry.register(Tool(
        name=name,
        description=description,
        function=func,
        schema=schema,
    ))

    # Step 4: restituisce la funzione originale senza modificarla.
    # La funzione rimane quindi utilizzabile sia direttamente,
    # come una normale funzione Python, sia attraverso il ToolRegistry.
    return func