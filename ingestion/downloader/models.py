from dataclasses import dataclass, field
from typing import Optional, Dict, Any

@dataclass
class DownloadTask:
    url: str
    dataset_code: str
    download_dir: Optional[str] = None
    filename: Optional[str] = None
    file_type: Optional[str] = None
    headers: Dict[str, str] = field(default_factory=dict)
    timeout: int = 30
    retry: int = 3
    params: Dict[str, Any] = field(default_factory=dict, repr=False)

    