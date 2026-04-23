from google.protobuf.descriptor import FieldDescriptor as DescFieldDescriptor

def _make_is_repeated(fd_type):
    def _is_repeated(self):
        return self.label == fd_type.LABEL_REPEATED
    return _is_repeated

def _make_is_map():
    def _is_map(self):
        try:
            return self.message_type and self.message_type.GetOptions().map_entry
        except Exception:
            return False
    return _is_map

_targets = [DescFieldDescriptor]
try:
    from google._upb._message import FieldDescriptor as UpbFieldDescriptor
    _targets.append(UpbFieldDescriptor)
except ImportError:
    pass

for _fd_type in _targets:
    if not hasattr(_fd_type, 'is_repeated'):
        _fd_type.is_repeated = property(_make_is_repeated(_fd_type))
    if not hasattr(_fd_type, 'is_map'):
        _fd_type.is_map = property(_make_is_map())

from a2a.types.a2a_pb2 import SendMessageRequest as _test
_real_fd_type = type(_test.DESCRIPTOR.fields[0])
if _real_fd_type not in _targets:
    if not hasattr(_real_fd_type, 'is_repeated'):
        _real_fd_type.is_repeated = property(_make_is_repeated(_real_fd_type))
    if not hasattr(_real_fd_type, 'is_map'):
        _real_fd_type.is_map = property(_make_is_map())
