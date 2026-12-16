"""Bounded YAML loading for the feature-docs YAML reads of em-workflow's
scripts (feature yaml-load-expansion-limits; FR1 to FR7).

One definition of the common limits and of the checks every read applies
before any Python object is built from a document: the input bytes, the
nesting depth, the number of nodes after aliases are expanded, recursive
aliases and merge keys. The scripts (tier.py, collect-retrospect.py and
verify-record.py) load this file by path and map every refusal to the failure
code of the read that needed it; this module knows nothing about codes, paths,
options or output. It opens no file by name, prints nothing and writes nothing.
Only PyYAML and the standard library are imported.

Contract of the checks, in order:

1. Bytes: the input is at most MAX_BYTES; exactly MAX_BYTES passes. Text is
   measured as its UTF-8 encoding.
2. During composition: a container at level MAX_DEPTH + 1 is refused before
   its children are composed (the root container is level 1); every node the
   composer creates and every alias occurrence counts one, and the count
   exceeding MAX_NODES is refused at that point; a merge-tagged node (a plain
   `<<` key or an explicit `!!merge` tag) is refused. A quoted `'<<'` is an
   ordinary string key.
3. A walk over the composed graph that follows aliases (the expanded tree),
   without recursion: every node is counted when it is pushed onto the pending
   list and the count of a container's children is checked before they are
   pushed; a container above MAX_DEPTH, a container found again on its own
   current path (a recursive alias) and a merge-tagged node are refused.
4. Only a graph that passed 1 to 3 is returned or constructed.

A refusal is always BoundedYamlError, whose message is fixed text: never input
text, a position or a path. Every other exception the loader raises (a syntax
error, a second document, a tag without a safe constructor, a character the
reader rejects) is turned into one such refusal without keeping the original
as context.
"""

import yaml

MAX_BYTES = 8388608
MAX_DEPTH = 64
MAX_NODES = 100000

MERGE_TAG = "tag:yaml.org,2002:merge"

# Sexagesimal numbers (1:59:59) are one node however many parts they have, and
# their conversion time grows quadratically with the part count.
MAX_SEXAGESIMAL_SEPARATORS = 16
_NUMERIC_TAGS = frozenset(
    ("tag:yaml.org,2002:int", "tag:yaml.org,2002:float")
)

# Tags whose safe constructors read a scalar; on a mapping they would take the
# value of its `=` key, so a shared scalar could be built many times over.
_SCALAR_ONLY_TAGS = frozenset(
    "tag:yaml.org,2002:" + name
    for name in ("binary", "bool", "int", "float", "timestamp", "str", "null")
)


class BoundedYamlError(Exception):
    """The one refusal of every check of this module."""


def _refuse(reason):
    raise BoundedYamlError(reason)


def read_limited(stream):
    """The bytes of the open binary STREAM when they are at most MAX_BYTES;
    at most MAX_BYTES + 1 bytes are taken from it in total."""
    chunks = []
    total = 0
    while total <= MAX_BYTES:
        chunk = stream.read(MAX_BYTES + 1 - total)
        if not chunk:
            break
        if not isinstance(chunk, bytes):
            _refuse("input is not bytes")
        chunks.append(chunk)
        total += len(chunk)
    if total > MAX_BYTES:
        _refuse("input is too large")
    return b"".join(chunks)


class _CheckedLoader(yaml.SafeLoader):
    """The safe loader with the composition-time checks of step 2."""

    def __init__(self, stream):
        super().__init__(stream)
        self._created = 0
        self._level = 0
        self._tag_chars = 0

    def compose_node(self, parent, index):
        self._created += 1
        if self._created > MAX_NODES:
            _refuse("too many nodes")
        if self.check_event(yaml.AliasEvent):
            return super().compose_node(parent, index)
        event = self.peek_event()
        tag = getattr(event, "tag", None)
        if isinstance(tag, str):
            self._tag_chars += len(tag)
            if self._tag_chars > MAX_BYTES:
                _refuse("tags are too large")
        container = isinstance(
            event, (yaml.SequenceStartEvent, yaml.MappingStartEvent)
        )
        if container:
            if event.tag == MERGE_TAG:
                _refuse("merge keys are not accepted")
            if event.tag in _SCALAR_ONLY_TAGS:
                _refuse("scalar tag on a collection is not accepted")
            self._level += 1
            if self._level > MAX_DEPTH:
                _refuse("nested too deeply")
        node = super().compose_node(parent, index)
        if container:
            self._level -= 1
        if node.tag == MERGE_TAG:
            _refuse("merge keys are not accepted")
        return node


# Marks the end of a container in the walk.
_LEAVE = object()


def _walk(root):
    """Step 3 on the graph below ROOT."""
    nodes = 1
    checked_scalars = set()
    on_path = set()
    pending = [(root, 1)]
    while pending:
        node, depth = pending.pop()
        if node is _LEAVE:
            # For the end marker the second member is the node's identity.
            on_path.discard(depth)
            continue
        if node.tag == MERGE_TAG:
            _refuse("merge keys are not accepted")
        if isinstance(node, yaml.ScalarNode):
            if (
                node.tag in _NUMERIC_TAGS
                and id(node) not in checked_scalars
            ):
                checked_scalars.add(id(node))
                if node.value.count(":") > MAX_SEXAGESIMAL_SEPARATORS:
                    _refuse("sexagesimal number has too many parts")
            continue
        if depth > MAX_DEPTH:
            _refuse("nested too deeply")
        if id(node) in on_path:
            _refuse("recursive alias")
        if isinstance(node, yaml.MappingNode):
            children = [child for pair in node.value for child in pair]
        else:
            children = node.value
        nodes += len(children)
        if nodes > MAX_NODES:
            _refuse("too many nodes")
        on_path.add(id(node))
        pending.append((_LEAVE, id(node)))
        pending.extend((child, depth + 1) for child in reversed(children))


def _text_of(data):
    """DATA as text after the byte limit of step 1."""
    if isinstance(data, str):
        if len(data) > MAX_BYTES:
            _refuse("input is too large")
        try:
            size = len(data.encode("utf-8"))
        except UnicodeError:
            size = None
        if size is None:
            _refuse("input is not UTF-8 text")
        if size > MAX_BYTES:
            _refuse("input is too large")
        return data
    if not isinstance(data, bytes):
        _refuse("input is not bytes or text")
    if len(data) > MAX_BYTES:
        _refuse("input is too large")
    try:
        return data.decode("utf-8")
    except UnicodeError:
        pass
    _refuse("input is not UTF-8 text")


def _compose(loader):
    """The root node of LOADER's single document after steps 2 and 3."""
    root = None
    failed = False
    try:
        root = loader.get_single_node()
        if root is not None:
            _walk(root)
    except BoundedYamlError:
        raise
    except Exception:
        failed = True
    if failed:
        # Outside the handler: the loader's own error, which quotes the
        # input, is not kept as the context of the refusal.
        _refuse("input is not one valid YAML document")
    return root


def compose_limited(data):
    """The root node of the single document of DATA (bytes decoded as strict
    UTF-8, or text), None for an empty stream; any violation of the checks of
    this module raises BoundedYamlError and nothing is constructed."""
    loader = _CheckedLoader(_text_of(data))
    try:
        return _compose(loader)
    finally:
        loader.dispose()


def load_limited(data):
    """The safe-constructed object of the single document of DATA, which
    passed every check of compose_limited first; None for an empty stream."""
    loader = _CheckedLoader(_text_of(data))
    try:
        root = _compose(loader)
        if root is None:
            return None
        failed = False
        try:
            value = loader.construct_document(root)
        except Exception:
            failed = True
        if failed:
            _refuse("input cannot be constructed")
        return value
    finally:
        loader.dispose()
