from fastapi import FastAPI, Response, HTTPException, status, Query
from pydantic import BaseModel, Field
from enum import Enum
from typing import Optional

app = FastAPI()

# all dbs
books = [
    {"id": 1, "title": "The Great Gatsby", "author": "F. Scott Fitzgerald", "genre": "Fiction", "is_available": True},
    {"id": 2, "title": "A Brief History of Time", "author": "Stephen Hawking", "genre": "Science", "is_available": True},
    {"id": 3, "title": "Sapiens", "author": "Yuval Noah Harari", "genre": "History", "is_available": False},
    {"id": 4, "title": "Clean Code", "author": "Robert C. Martin", "genre": "Tech", "is_available": True},
    {"id": 5, "title": "The Pragmatic Programmer", "author": "Andrew Hunt", "genre": "Tech", "is_available": False},
    {"id": 6, "title": "Dune", "author": "Frank Herbert", "genre": "Fiction", "is_available": True}
]

borrow_records = []
record_counter = 1
queue = []


# Validation and Parameters Fields
class GenreField(str, Enum):
    fiction="Fiction"
    science="Science"
    history="History"
    tech="Tech"

class NewBookReq(BaseModel):
    title: str=Field(..., min_length=2),
    author: str=Field(..., min_length=2),
    genre: str=Field(..., min_length=2)
    is_available: bool=True

class MemberTypeField(str, Enum):
    regular= "regular"
    premium= "premium"

class BorrowRequest(BaseModel):
    member_name: str =  Field(min_length=2)
    book_id: int = Field(gt=0)
    borrow_days: int = Field(le=60)
    member_id: str = Field(min_length=4)
    member_type: MemberTypeField = MemberTypeField.regular

class SortByField(str, Enum):
    title="title"
    author="author"
    genre="genre"

class OrderByField(str, Enum):
    asc = "asc"
    desc = "desc"

# helper function
def find_book(book_id):
    return next((book for book in books if book['id']==book_id), None)

def calculate_due_date(borrow_days: int, member_type: str):
    base_day = 15

    limit = 30 if member_type=="regular" else 60

    if borrow_days>limit:
        return [-1, limit]
    due_day = base_day+borrow_days
    return f"Return by: Day {due_day}"

def filter_books_logic(genre: str=None, author: str=None, is_available:bool=None):
    filtered_result = books
    if genre:
        filtered_result = [book for book in books if book['genre'].lower()==genre.lower()]
    if author:
        filtered_result = [book for book in books if book['author'].lower()==author.lower()]
    if is_available:
        filtered_result = [book for book in books if book['is_available']==is_available]
    return filtered_result

def create_borrow_record(borrow_req: BorrowRequest):
    global record_counter
    book_to_borrow = find_book(borrow_req.book_id)
    if not book_to_borrow:
        return {'error': 'Book not found!'}
    if not book_to_borrow['is_available']:
        return {'error': 'Book already borrowed!'}
    
    borrow_due_date = calculate_due_date(borrow_req.borrow_days, borrow_req.member_type.value)
    if borrow_due_date[0]==-1:
        return {"Error": f"'{borrow_req.member_type.value.capitalize()}' members are capped at {borrow_due_date[1]} days."}
    book_to_borrow['is_available'] = False
    new_borrow_record = {
        'record_id': record_counter,
        'member_id': borrow_req.member_id,
        'member_name': borrow_req.member_name,
        'book_id': borrow_req.book_id,
        'book_title': book_to_borrow['title'],
        'borrow_days': borrow_req.borrow_days,
        'member_type': borrow_req.member_type.value,
        'due_date': borrow_due_date
    }
    borrow_records.append(new_borrow_record)
    record_counter+=1
    return new_borrow_record

# Routes
@app.get("/")
def home():
    return {'message': 'Welcome to City Public Library.'}

@app.get("/books/summary")
def get_books_summary():
    genre_count = {}
    for book in books:
        genre = book['genre']
        genre_count[genre] = genre_count.get(genre, 0)+1
    is_available = sum(1 for book in books if book['is_available']==True)
    return {
        'total_books': len(books),
        'available_count': is_available,
        'borrowed_count': len(borrow_records),
        'genre_breakdown': genre_count

    }

@app.get("/books/fitler")
def get_filtered_books(
    genre: Optional[GenreField]=None,
    author: Optional[str]=None,
    is_available: Optional[bool]=None
):
    filtered_books = filter_books_logic(genre, author, is_available)
    if not filtered_books:
        return {
            'total': 0,
            'books': [],
            'message': 'No books match search criteria'
            
        }
    return {
        'total': len(filtered_books),
        'books': filtered_books
    }

@app.get("/books/search")
def search_in_books(keyword: str=Query(...,min_length=1)):
    k=keyword.lower()
    result = [book for book in books if (k in book['title'].lower() or k in book['author'].lower())]
    return {
        'keyword': keyword,
        'total': len(result),
        'result': result
    }
    
@app.get("/books/sort")
def sort_books(
    sort_by: SortByField=SortByField.title,
    order: OrderByField=OrderByField.asc
):
    result = list(books)
    is_reverse = (order==OrderByField.desc)
    try:
        result = sorted(result, key= lambda book: str(book[sort_by.value].lower()), reverse=is_reverse)
    except Exception as e:
        raise HTTPException(500, detail=str(e))
    return {
        'sort_by': sort_by.value,
        'order': order.value,
        'result': result
    }

@app.get("/books/page")
def get_paginated_books(
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(3, gt=0, le=10, description="Items per page")
):
    start = (page - 1) * limit
    end = start + limit
    
    sliced_books = books[start:end]
    total_pages = (len(books) + limit - 1) // limit

    return {
        "total_books": len(books),
        "total_pages": total_pages,
        "current_page": page,
        "limit": limit,
        "results": sliced_books
    }

@app.get("/books/browse")
def browse_books(
    genre: Optional[GenreField] = None,
    author: Optional[str] = None,
    sort_by: SortByField = SortByField.title,
    order: OrderByField = OrderByField.asc,
    page: int = Query(1, ge=1),
    limit: int = Query(3, gt=0, le=10)
):
    filtered = filter_books_logic(genre.value if genre else None, author)

    is_reverse = (order == OrderByField.desc)
    sorted_list = sorted(
        filtered, 
        key=lambda b: str(b[sort_by.value]).lower(), 
        reverse=is_reverse
    )

    start = (page - 1) * limit
    end = start + limit
    final_results = sorted_list[start:end]

    return {
        "total_matches": len(sorted_list),
        "results": final_results,
        "page": page
    }

@app.get("/books/{book_id}")
def get_book_by_id(book_id: int):
    result = find_book(book_id)
    if result:
        return {
            'book_details': result
        }
    return {'error': 'Book not found!'}

@app.get("/books")
def get_Books():
    if books:
        is_available = sum(1 for book in books if book['is_available']==True)
        return {
            'books': books,
            'total': len(books),
            'is_available': is_available
        }
    return {
        'message': 'No books details added to database!'
    }


@app.post("/books")
def add_new_book(new_book_req: NewBookReq, response:Response):
    new_book_entry = {
        'id': len(books)+1,
        'title': new_book_req.title,
        'author': new_book_req.author,
        'genre': new_book_req.genre,
        'is_available': new_book_req.is_available
    }
    duplicate_entry = next((book for book in books if book['title'].lower()==new_book_req.title.lower()), None)
    if duplicate_entry:
        response.status_code = status.HTTP_400_BAD_REQUEST
        return {
            'message': 'Duplicate Entry! Book already exists!'
        }
    books.append(new_book_entry)
    response.status_code = status.HTTP_201_CREATED
    return {
        'message': f"New book added successfully!",
        'books': new_book_entry
    }

@app.put("/books/{book_id}")
def update_book(
    book_id:int,
    genre: Optional[str]= Query(None, min_length=2),
    is_available: Optional[bool]= Query(None)
):
    if book_id > len(books):
        raise HTTPException(404, 'Book not found!')

    book_to_update = find_book(book_id)
    if genre:
        book_to_update['genre']=genre
    if is_available:
        book_to_update['is_available']=is_available
    return {
        'message': 'Book Updated Successfully!',
        'book': book_to_update
    }

@app.delete("/books/{book_id}")
def delete_book(book_id):
    book = find_book(int(book_id))
    if not book:
        raise HTTPException(404, detail='Book not found!')
    book_index = book['id']-1
    books.pop(book_index)
    return {
        'message': 'Book deleted successfully!',
        'deleted_book': book
    }

@app.get("/borrow-records/search")
def search_borrow_records(member_name: str = Query(..., min_length=2)):
    m_name = member_name.lower()
    
    results = [
        record for record in borrow_records 
        if m_name in record['member_name'].lower()
    ]
    
    if not results:
        return {"message": f"No borrow records found for '{member_name}'", "results": []}

    return {
        "search_term": member_name,
        "count": len(results),
        "records": results
    }

@app.get("/borrow-record")
def get_borrow_record():
    if borrow_records:
        return {
            'borrow-record': borrow_records,
            'total': len(borrow_records)
        }
    return {
        'message': 'borrow-record is empty!'
    }

@app.post("/borrow")
def borrow_book(borrow_req: BorrowRequest):
    return create_borrow_record(borrow_req)


@app.post("/queue/add")
def add_to_borrow_queue(book_id:int, member_name:str, member_type: MemberTypeField=MemberTypeField.regular):
    book = find_book(book_id)
    if not book:
        return {
            'error': 'Book not found'
        }
    if not book['is_available']:
        new_queue_entry = {
            'book_id': book_id,
            'member_name': member_name,
            'member_type': member_type
        }
        queue.append(new_queue_entry)
        return {
            'message': 'Borrow request added to the queue!',
            'entry': new_queue_entry,
        }
    else:
        return {
            'message': 'Book is available to borrow'
        }

@app.get("/queue")
def get_queue():
    if not queue:
        return {
            'message': 'Queue is empty!'
        }
    return {
        'total': len(queue),
        'queue': queue
    }

@app.post("/return/{book_id}")
def return_book(book_id: int):
    book_to_return = find_book(book_id)
    if not book_to_return:
        return{
            'error': 'Book not found!'
        }
    book_to_return['is_available']=True
    
    book_in_queue = next((entry for entry in queue if entry['book_id']==book_id), None)
    if book_in_queue:
        member_name, member_type = book_in_queue['member_name'], book_in_queue['member_type']
        member_id = ('REG' if member_type == "regular" else 'PRE')+member_type[:3].capitalize()
        borrow_days = 10 if member_type == "regular" else 30
        borrow_req = BorrowRequest(**book_in_queue, member_id=member_id, borrow_days=borrow_days)
        record = create_borrow_record(borrow_req)
        return {
            'message': 'Book returned and re-assigned',
            'record': record
        }
    else:
        return {
            'message': 'Book returned and is available'
        }
