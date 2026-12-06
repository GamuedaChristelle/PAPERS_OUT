from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from database import get_db_connection
from dependencies import require_operator
from record_store import RecordStore, from_record, to_record

router = APIRouter(prefix='/api/records', tags=['Print Records'])
store = RecordStore(Path(__file__).resolve().parent / 'record_data' / 'print_records.jsonl')


def recent_jobs(limit):
    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute('SELECT job_type, page_count, paper_size, is_color FROM print_jobs ORDER BY created_at DESC, job_id DESC LIMIT %s', (limit,))
            rows = cursor.fetchall()
        finally:
            cursor.close()
    finally:
        connection.close()
    return [from_record({**row, 'is_color': bool(row['is_color'])}) for row in rows]


def handle(action):
    try:
        return action()
    except FileNotFoundError as error:
        raise HTTPException(404, 'No saved records yet. Save a snapshot first.') from error
    except PermissionError as error:
        raise HTTPException(503, 'Record file access denied. Check server permissions.') from error
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    except OSError as error:
        raise HTTPException(503, 'Record storage is unavailable. Try again later.') from error


@router.post('/save')
def save(user=Depends(require_operator)):
    def action():
        jobs = recent_jobs(3)
        store.save(jobs)
        return {'message': f'Snapshot replaced with {len(jobs)} record(s).'}
    return handle(action)


@router.post('/append')
def append(user=Depends(require_operator)):
    def action():
        jobs = recent_jobs(1)
        store.save(jobs, append=True)
        return {'message': 'Latest specification appended. Repeated snapshots are allowed.'}
    return handle(action)


@router.get('/read')
def read(user=Depends(require_operator)):
    return handle(lambda: {'records': [to_record(job) for job in store.load()]})


@router.post('/restore')
def restore(user=Depends(require_operator)):
    def action():
        jobs = store.load()  # fresh objects, not retained in memory between requests
        return {'records': [{**to_record(job), 'object_class': type(job).__name__,
                             'calculated_cost': str(job.calculate_cost())} for job in jobs],
                'message': f'{len(jobs)} objects restored; live orders unchanged.'}
    return handle(action)
