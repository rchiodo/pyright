from io import IOBase, StringIO
from shutil import copyfileobj
from typing import cast


source = StringIO("payload")
target = StringIO()
copyfileobj(cast(IOBase, source), cast(IOBase, target))
assert target.getvalue() == "payload"
