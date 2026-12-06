"""Readable JSON Lines snapshots of print specifications; never restores live orders."""
import json
from pathlib import Path
from threading import RLock
from tempfile import NamedTemporaryFile
from pricing import StandardPrintJob, RushPrintJob, PRINT_RATES

CLASSES = {'Standard': StandardPrintJob, 'Rush': RushPrintJob}
FIELDS = {'job_type', 'page_count', 'paper_size', 'is_color'}


def from_record(record):
    if not isinstance(record, dict) or set(record) != FIELDS:
        raise ValueError('Invalid record fields.')
    kind, pages, paper, color = (record[k] for k in ('job_type','page_count','paper_size','is_color'))
    if (not isinstance(kind, str) or kind not in CLASSES or type(pages) is not int
            or pages <= 0 or not isinstance(paper, str) or paper not in PRINT_RATES
            or type(color) is not bool):
        raise ValueError('Invalid printing specifications.')
    return CLASSES[kind](pages, paper, color)


def to_record(job):
    kind = next((key for key, cls in CLASSES.items() if type(job) is cls), None)
    record = dict(job_type=kind, page_count=job._page_count,
                  paper_size=job._paper_size, is_color=job._is_color)
    from_record(record)  # validate before saving
    return record


class RecordStore:
    def __init__(self, path):
        self.path = Path(path)
        self.lock = RLock()

    def save(self, jobs, append=False):
        lines = ''.join(json.dumps(to_record(job), ensure_ascii=False) + '\n' for job in jobs)
        if not lines:
            raise ValueError('No print records to save.')
        with self.lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if append:
                if self.path.exists():
                    self.load()  # reject malformed existing records before appending
                with self.path.open('a', encoding='utf-8') as file:
                    file.write(lines)
            else:
                # Write a new snapshot atomically; old data survives a failed write.
                temp = None
                try:
                    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.path.parent,
                                            delete=False) as file:
                        temp = Path(file.name)
                        file.write(lines)
                    temp.replace(self.path)
                finally:
                    if temp is not None and temp.exists():
                        temp.unlink()

    def load(self):
        with self.lock:
            with self.path.open('r', encoding='utf-8') as file:
                jobs = []
                for number, line in enumerate(file, 1):
                    try:
                        jobs.append(from_record(json.loads(line)))
                    except (ValueError, TypeError) as error:
                        raise ValueError(f'Invalid saved record on line {number}.') from error
                return jobs
