"""Filesystem tools: read, write, list, delete — all bounded to the workspace."""

from pathlib import Path
from harness.tools.registry import tool


# Definisce la directory di lavoro (workspace).
# Tutti i tool del filesystem devono operare all'interno di questa directory.
# resolve() converte il percorso relativo in un percorso assoluto e canonico.
# Questa operazione viene eseguita una sola volta, all'importazione del modulo.
WORKSPACE = Path("./workspace").resolve()

# Crea la directory workspace se non esiste già.
# exist_ok=True evita di generare un errore se la directory esiste.
# L'operazione è quindi idempotente.
WORKSPACE.mkdir(exist_ok=True)


def _resolve_path(path: str) -> Path:
    """
    Resolve `path` against the workspace and confirm it stays inside.

    Raises ValueError if the resolved path escapes WORKSPACE — this is the
    hard constraint that prevents the agent from reading or modifying
    anything outside its sandbox.
    """
    # Step 1: combina il percorso ricevuto con quello del workspace
    # e lo converte in un percorso assoluto e canonico.
    # resolve() risolve anche i collegamenti simbolici e i segmenti "..",
    # che consentono di risalire alle directory superiori.
    target = (WORKSPACE / path).resolve()

    # Step 2: verifica che il percorso risultante sia ancora
    # all'interno del workspace.
    # Se il percorso punta all'esterno, genera un'eccezione.
    # Questo controllo è una misura di sicurezza contro il path traversal.
    if not target.is_relative_to(WORKSPACE):
        raise ValueError(f"path escapes workspace: {path}")

    # Restituisce il percorso dopo aver verificato che sia consentito.
    return target


# Il decoratore @tool registra automaticamente la funzione
# nel Tool Registry, rendendola disponibile al LLM.
@tool
def read(path: str) -> str:
    """Read the contents of a file from the workspace, by path."""

    # Verifica il percorso tramite _resolve_path() e legge
    # l'intero contenuto testuale del file tramite read_text().
    # Il contenuto viene restituito sotto forma di stringa.
    return _resolve_path(path).read_text()


@tool
def write(path: str, content: str) -> str:
    """Write content to a file in the workspace, creating it if needed.
    Overwrites the file if it already exists. Returns confirmation with byte count."""

    # Step 1: risolve e verifica il percorso del file di destinazione,
    # assicurandosi che si trovi all'interno del workspace.
    target = _resolve_path(path)

    # Step 2: verifica che le directory superiori al file esistano.
    # parents=True crea automaticamente tutte le directory mancanti.
    # In questo modo è possibile scrivere in percorsi annidati come
    # "notes/research/findings.md" senza creare prima le singole cartelle.
    target.parent.mkdir(parents=True, exist_ok=True)

    # Step 3: scrive il contenuto nel file.
    # Se il file non esiste, viene creato.
    # Se esiste già, il suo contenuto viene completamente sovrascritto.
    target.write_text(content)

    # Step 4: restituisce al modello un messaggio di conferma
    # contenente il percorso e la lunghezza del contenuto scritto.
    # Nota: len(content) conta i caratteri, non necessariamente i byte.
    return f"wrote {len(content)} bytes to {path}"


@tool
def list(path: str = ".") -> str:
    """List the files and directories at the given path inside the workspace.
    Defaults to the workspace root. Returns one entry per line."""

    # Step 1: risolve e verifica il percorso richiesto.
    # Il valore predefinito "." indica la directory corrente rispetto
    # al workspace, quindi la sua directory principale.
    target = _resolve_path(path)

    # Step 2: verifica che il percorso corrisponda a una directory.
    # In caso contrario, restituisce un messaggio di errore
    # che il modello può interpretare.
    if not target.is_dir():
        return f"error: not a directory: {path}"

    # Step 3: recupera tutti i file e le directory direttamente contenuti
    # nel percorso indicato e li ordina per ottenere un output deterministico.
    entries = sorted(target.iterdir())

    # Costruisce una stringa contenente un elemento per ogni riga.
    # Aggiunge "/" alla fine del nome delle directory, così che
    # il modello possa distinguerle facilmente dai file.
    # L'operazione non esplora ricorsivamente le sottodirectory.
    return "\n".join(e.name + ("/" if e.is_dir() else "") for e in entries)


@tool
def mkdir(path: str) -> str:
    """Create a directory in the workspace, including any parent directories.
    No error if the directory already exists."""

    # Step 1: risolve e verifica il percorso della directory da creare,
    # assicurandosi che rimanga all'interno del workspace.
    target = _resolve_path(path)

    # Step 2: crea la directory richiesta.
    # parents=True permette di creare l'intera gerarchia di directory
    # mancanti attraverso una singola chiamata.
    # exist_ok=True evita errori se la directory esiste già,
    # rendendo l'operazione idempotente.
    target.mkdir(parents=True, exist_ok=True)

    # Restituisce al modello un messaggio di conferma.
    return f"created directory {path}"


@tool
def delete(path: str) -> str:
    """Delete a file from the workspace. Will not delete directories."""

    # Step 1: risolve e verifica il percorso del file da eliminare,
    # assicurandosi che si trovi all'interno del workspace.
    target = _resolve_path(path)

    # Step 2: impedisce la cancellazione delle directory.
    # Una cancellazione ricorsiva avrebbe un impatto potenzialmente
    # troppo elevato (blast radius) in questa fase del corso.
    # Nel Capitolo 3 il workspace risiede infatti sul sistema host.
    # Questa limitazione verrà allentata nel Capitolo 5.
    if target.is_dir():
        return f"error: refusing to delete directory: {path}"

    # Step 3: elimina il file tramite unlink().
    # Se il file non esiste, viene generata un'eccezione,
    # che sarà intercettata dal metodo dispatch() del Tool Registry
    # quando la funzione viene eseguita attraverso di esso.
    target.unlink()

    # Restituisce al modello la conferma dell'avvenuta eliminazione.
    return f"deleted {path}"