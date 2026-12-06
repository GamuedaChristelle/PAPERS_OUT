import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from record_store import RecordStore, from_record, to_record
from pricing import StandardPrintJob, RushPrintJob

class RecordsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'records.jsonl'
        self.store = RecordStore(self.path)
        self.jobs = [StandardPrintJob(3,'A4',False), RushPrintJob(5,'A4',True), StandardPrintJob(2,'Legal',False)]

    def test_save_clear_restore(self):
        expected = [(type(j),j.calculate_cost()) for j in self.jobs]
        self.store.save(self.jobs)
        self.jobs.clear()
        restored = RecordStore(self.path).load()
        self.assertEqual([(type(j),j.calculate_cost()) for j in restored], expected)

    def test_append_and_overwrite(self):
        self.store.save(self.jobs[:2])
        self.store.save(self.jobs[2:], append=True)
        self.assertEqual(len(RecordStore(self.path).load()),3)
        self.store.save(self.jobs[:1])
        self.assertEqual(len(self.store.load()),1)

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError): self.store.load()

    def test_permission_error_simulated(self):
        with patch.object(Path,'open',side_effect=PermissionError('test')):
            with self.assertRaises(PermissionError): self.store.load()

    def test_malformed_record(self):
        self.path.write_text('{broken\n',encoding='utf-8')
        with self.assertRaises(ValueError): self.store.load()

    def test_invalid_fields(self):
        record = to_record(self.jobs[0]); record['page_count'] = -1
        with self.assertRaises(ValueError): from_record(record)

if __name__ == '__main__': unittest.main(verbosity=2)
