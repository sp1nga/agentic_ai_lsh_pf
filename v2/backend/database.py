import psycopg2
from sqlalchemy import create_engine, inspect, text, MetaData, Table
from sqlalchemy import exc as sa_exc
import warnings

# Suppress SAWarning for vector type not recognized (pgvector)
warnings.filterwarnings("ignore", category=sa_exc.SAWarning, message="Did not recognize type 'vector'")
from couchbase.options import ClusterOptions, QueryOptions
from couchbase.cluster import Cluster
from couchbase.auth import PasswordAuthenticator
import couchbase.subdocument
from datetime import timedelta
import uuid
from datetime import datetime
import pandas as pd
import os
import hashlib
import logging
from utils import trim_messages

# Get the same logger instance from main.py
logger = logging.getLogger(__name__)

# -------------------------------------------------------------------
# Database Configuration
# -------------------------------------------------------------------
DB_CONFIG = {
    "dbname": "vectordb",
    "user": "postgres",
    "password": os.getenv("DB_PASSWORD", "pass1234"),
    "host": "192.168.10.226", # Changed from localhost to 192.168.10.226
    "port": 5432
}

# Couchbase Configuration
CB_HOST = "couchbase://192.168.10.226"
CB_USER = "Administrator"
CB_PASS = os.getenv("CB_PASSWORD", "corners1234")
CB_BUCKET = "app_db"
CB_SCOPE = "agentic_app"

# -------------------------------------------------------------------
# Database Connections
# -------------------------------------------------------------------
def get_db_connection():
    """Returns a psycopg2 connection."""
    return psycopg2.connect(**DB_CONFIG)

def get_sqlalchemy_engine():
    """Returns a SQLAlchemy engine."""
    DATABASE_URL = f"postgresql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['dbname']}"
    return create_engine(DATABASE_URL, echo=False, pool_pre_ping=True)

# Global variable to store the cluster instance
_CB_CLUSTER = None
_USE_MOCK = False

class MockCollection:
    """Mock Couchbase Collection using in-memory dict."""
    def __init__(self, name):
        self.name = name
        self.data = {} # Key -> Doc

    def get(self, key):
        if key in self.data:
            # Return an object with content_as property
            class Result:
                def __init__(self, content): self.content = content
                @property
                def content_as(self): return lambda _: self.content
            return Result(self.data[key])
        raise Exception("Document not found")

    def insert(self, key, value):
        if key in self.data:
            raise Exception("Document already exists")
        self.data[key] = value

    def upsert(self, key, value):
        self.data[key] = value

class MockCluster:
    """Mock Couchbase Cluster."""
    def __init__(self):
        self.buckets = {}

    def bucket(self, name):
        if name not in self.buckets:
            self.buckets[name] = MockBucket(name)
        return self.buckets[name]
    
    def query(self, sql, options=None):
        # Very basic mock query parser for our specific use cases
        # This is NOT a full N1QL parser.
        # Supported: SELECT * FROM ... WHERE tid = "..." ORDER BY ...
        logger.warning(f"⚠️ Mock Query Executed: {sql}")
        
        # Extract TID from SQL (Specific to our app's logic)
        import re
        tid_match = re.search(r'tid = "(.*?)"', sql)
        if tid_match:
            tid = tid_match.group(1)
            # Search in chats collection
            # Assuming we can access the global mock data or just return empty for now
            # For a proper mock, we'd need a global store. 
            # Let's use a simplified approach: return empty list or try to find in global store if possible.
            # Since we can't easily access the specific collection instance here without a global store,
            # we will rely on the fact that this is a fallback.
            return [] 
        return []

class MockBucket:
    def __init__(self, name):
        self.name = name
        self.scopes = {}
    
    def scope(self, name):
        if name not in self.scopes:
            self.scopes[name] = MockScope(name)
        return self.scopes[name]

class MockScope:
    def __init__(self, name):
        self.name = name
        self.collections = {}
    
    def collection(self, name):
        if name not in self.collections:
            # Use a global dictionary for persistence across calls in Mock Mode
            if name not in _MOCK_DATA_STORE:
                _MOCK_DATA_STORE[name] = MockCollection(name)
            self.collections[name] = _MOCK_DATA_STORE[name]
        return self.collections[name]

# Global Mock Store
_MOCK_DATA_STORE = {}

def get_couchbase_collection(collection_name="chats"):
    """Returns the Couchbase collection object using a singleton cluster instance."""
    global _CB_CLUSTER, _USE_MOCK
    
    if _USE_MOCK:
        if _CB_CLUSTER is None:
            _CB_CLUSTER = MockCluster()
        # Return mock collection
        # Re-implement logic to traverse mock cluster
        bucket = _CB_CLUSTER.bucket(CB_BUCKET)
        return bucket.scope(CB_SCOPE).collection(collection_name), _CB_CLUSTER

    if _CB_CLUSTER is None:
        try:
            logger.info("🔌 Connecting to Couchbase Cluster...")
            _CB_CLUSTER = Cluster(CB_HOST, ClusterOptions(PasswordAuthenticator(CB_USER, CB_PASS)))
            # Force a check to ensure connection is established
            _CB_CLUSTER.wait_until_ready(timedelta(seconds=3))
            logger.info("✅ Couchbase Connected!")
        except Exception as e:
            logger.error(f"❌ Failed to connect to Couchbase: {e}")
            logger.warning("⚠️ Switching to MOCK MODE (In-Memory Database)")
            _USE_MOCK = True
            _CB_CLUSTER = MockCluster()
            bucket = _CB_CLUSTER.bucket(CB_BUCKET)
            return bucket.scope(CB_SCOPE).collection(collection_name), _CB_CLUSTER

    bucket = _CB_CLUSTER.bucket(CB_BUCKET)
    return bucket.scope(CB_SCOPE).collection(collection_name), _CB_CLUSTER

# -------------------------------------------------------------------
# Vector Search Functions
# -------------------------------------------------------------------
def _build_filter_conditions(query, table, filters):
    """
    Helper to add WHERE clauses to a SQLAlchemy query based on filters.
    """
    if not filters:
        return query
        
    # Mapping filter keys to table columns
    # Adjust column names based on the table schema
    
    # Common filters
    if "year" in filters:
        try:
            year_val = int(filters["year"])
            # Check if table has 'year' column or 'date' column
            if hasattr(table.c, "year"):
                query = query.where(table.c.year == year_val)
            elif hasattr(table.c, "date"):
                # Assuming date column, extract year
                from sqlalchemy import extract
                query = query.where(extract('year', table.c.date) == year_val)
        except:
            pass
            
    if "season" in filters and hasattr(table.c, "season"):
        query = query.where(table.c.season == filters["season"])
        
    if "region" in filters and hasattr(table.c, "region"):
        query = query.where(table.c.region == filters["region"])
        
    # Trade / Task filters
    # Try to match with available columns
    if "trade" in filters:
        val = filters["trade"]
        if hasattr(table.c, "trade"):
            query = query.where(table.c.trade == val)
        elif hasattr(table.c, "trade_major_category"): # For accident_similarity_search
            # Try both major and minor if unsure, or just major
            from sqlalchemy import or_
            conditions = [table.c.trade_major_category == val]
            if hasattr(table.c, "trade_minor_category"):
                conditions.append(table.c.trade_minor_category == val)
            query = query.where(or_(*conditions))
            
    if "task" in filters:
        val = filters["task"]
        if hasattr(table.c, "task"):
            query = query.where(table.c.task == val)
        elif hasattr(table.c, "work_process"): # Mapping task to work_process if needed
            query = query.where(table.c.work_process == val)

    # Site Vector Search Filters
    if "issue_type" in filters and hasattr(table.c, "issue_type"):
        query = query.where(table.c.issue_type == filters["issue_type"])
        
    if "region_headquarters" in filters and hasattr(table.c, "region_headquarters"):
        query = query.where(table.c.region_headquarters == filters["region_headquarters"])
        
    if "project_type" in filters and hasattr(table.c, "project_type"):
        query = query.where(table.c.project_type == filters["project_type"])
        
    if "construction_scale" in filters and hasattr(table.c, "construction_scale"):
        query = query.where(table.c.construction_scale == filters["construction_scale"])

    # Add more mappings as needed based on SCHEMA_DESCRIPTIONS
    
    return query

def run_sif_vector_search(query_embedding, top_k=5, filters=None):
    """
    Searches the SIF_case table using vector similarity with metadata filtering.
    """
    engine = get_sqlalchemy_engine()
    metadata = MetaData()
    # Reflect table to get columns
    try:
        sif_table = Table('sif_case', metadata, autoload_with=engine)
    except Exception as e:
        print(f"Error reflecting table: {e}")
        return []

    from sqlalchemy import select, text, literal_column
    
    # Calculate cosine distance: 1 - (embedding <=> query)
    # Note: pgvector uses <=> for cosine distance. 
    # But here we want similarity. 
    # Usually we order by distance ASC.
    
    # Using literal_column for vector operator to allow labeling
    distance_expr = literal_column(f"embedding <=> '{str(query_embedding)}'")
    
    stmt = select(
        sif_table.c.id, sif_table.c.trade, sif_table.c.task, sif_table.c.unit_task, 
        sif_table.c.accident_detail, sif_table.c.causal_object, sif_table.c.causal_factor, 
        sif_table.c.prevention_measure, sif_table.c.year, sif_table.c.month, sif_table.c.season,
        distance_expr.label("distance")
    )
    
    # Apply Filters
    stmt = _build_filter_conditions(stmt, sif_table, filters)
    
    # Order by distance and limit
    stmt = stmt.order_by(distance_expr).limit(top_k)
    
    results = []
    try:
        with engine.connect() as conn:
            rows = conn.execute(stmt).fetchall()
            for r in rows:
                results.append({
                    "id": r.id, "trade": r.trade, "task": r.task, "unit_task": r.unit_task,
                    "accident_detail": r.accident_detail, "causal_object": r.causal_object, 
                    "causal_factor": r.causal_factor, "prevention_measure": r.prevention_measure,
                    "year": r.year, "month": r.month, "season": r.season, 
                    "similarity": 1 - float(r.distance) # Convert distance to similarity
                })
    except Exception as e:
        import traceback
        logger.error(f"❌ SIF Search Error: {e}")
        traceback.print_exc()
        
    return results

def run_hybrid_vector_search(query_text, query_embedding, top_k=5, filters=None):
    """
    Searches the accident_similarity_search table using hybrid search (vector + keyword) with filtering.
    """
    engine = get_sqlalchemy_engine()
    metadata = MetaData()
    try:
        acc_table = Table('accident_similarity_search', metadata, autoload_with=engine)
    except Exception as e:
        print(f"Error reflecting table: {e}")
        return []

    from sqlalchemy import select, text, func, or_
    
    q_vec_str = str(query_embedding)
    tsquery_str = " | ".join(query_text.split())
    
    # We will use a simplified approach for hybrid with SQLAlchemy:
    # 1. Filter first
    # 2. Calculate scores
    # Since we can't easily do the complex CTE join in pure SQLAlchemy builder without being verbose,
    # we will construct the SQL string dynamically or use a simpler weighted sort if filters are present.
    
    # Let's use raw SQL with dynamic WHERE clause injection for the hybrid logic to keep the complex scoring logic intact.
    # But we need to inject WHERE clauses into both CTEs or the final merge.
    # Actually, filtering on the final result is safer and easier.
    
    # Construct WHERE clause from filters
    where_clauses = []
    params = {}
    
    if filters:
        if "year" in filters:
            try:
                y = int(filters["year"])
                where_clauses.append(f"EXTRACT(YEAR FROM date) = {y}")
            except: pass
        if "season" in filters:
            where_clauses.append(f"season = '{filters['season']}'")
        if "region" in filters:
            where_clauses.append(f"region = '{filters['region']}'")
        if "trade" in filters:
            val = filters["trade"]
            where_clauses.append(f"(trade_major_category = '{val}' OR trade_minor_category = '{val}')")
        # Add other filters as needed
            
    where_sql = "AND " + " AND ".join(where_clauses) if where_clauses else ""
    
    # Hybrid Query with Dynamic Filters
    # Note: We apply filters to the final selection to ensure we get relevant results
    # But for performance, pushing down to CTEs is better. 
    # For now, let's apply to the CTEs to reduce search space.
    
    sql = f"""
        WITH dense AS (
            SELECT id, 1 - (vector <=> :q_vec) AS dense_score
            FROM accident_similarity_search
            WHERE 1=1 {where_sql}
            ORDER BY vector <=> :q_vec LIMIT 200
        ), sparse AS (
            SELECT id, ts_rank_cd(text_tsv, to_tsquery('simple', :tsquery)) AS sparse_score
            FROM accident_similarity_search
            WHERE text_tsv @@ to_tsquery('simple', :tsquery) {where_sql}
            ORDER BY sparse_score DESC LIMIT 200
        ), merged AS (
            SELECT
                COALESCE(d.id, s.id) AS id,
                (0.7 * COALESCE(d.dense_score, 0)) + (0.3 * COALESCE(s.sparse_score, 0)) AS hybrid_score
            FROM dense d FULL OUTER JOIN sparse s ON d.id = s.id
        )
        SELECT m.id, sa.pre_embedding_text, sa.accident_name
        FROM merged m 
        JOIN accident_similarity_search sa ON sa.id = m.id
        ORDER BY hybrid_score DESC LIMIT :top_k;
    """
    
    results = []
    try:
        with engine.connect() as conn:
            rows = conn.execute(text(sql), {
                "q_vec": q_vec_str, 
                "tsquery": tsquery_str, 
                "top_k": top_k
            }).fetchall()
            
            for r in rows:
                results.append({
                    "id": r.id, 
                    "content": f"[{r.accident_name}] {r.pre_embedding_text}"
                })
    except Exception as e:
        import traceback
        logger.error(f"❌ Hybrid Search Error: {e}")
        traceback.print_exc()
        
    return results

def run_site_vector_search(query_embedding, top_k=5, filters=None):
    """
    Searches the site_vector_search table using vector similarity with metadata filtering.
    """
    engine = get_sqlalchemy_engine()
    metadata = MetaData()
    try:
        site_table = Table('site_vector_search', metadata, autoload_with=engine)
    except Exception as e:
        print(f"Error reflecting table: {e}")
        return []

    from sqlalchemy import select, literal_column
    
    # Calculate cosine distance
    distance_expr = literal_column(f"vector <=> '{str(query_embedding)}'")
    
    stmt = select(
        site_table.c.issue_id, site_table.c.site_id, site_table.c.inspection_round,
        site_table.c.issue_type, site_table.c.issue_text, site_table.c.region_headquarters,
        site_table.c.project_type, site_table.c.contractor_name, site_table.c.site_name,
        site_table.c.construction_months, site_table.c.construction_scale,
        site_table.c.construction_start_date, site_table.c.construction_end_date,
        site_table.c.construction_cost_krw, site_table.c.regular_workers,
        site_table.c.progress_rate, site_table.c.responsible_engineer_risk_assessment,
        site_table.c.tower_crane_installation, site_table.c.is_fatal,
        site_table.c.num_deaths, site_table.c.num_injuries,
        distance_expr.label("distance")
    )
    
    # Apply Filters
    stmt = _build_filter_conditions(stmt, site_table, filters)
    
    # Order by distance and limit
    stmt = stmt.order_by(distance_expr).limit(top_k)
    
    results = []
    try:
        with engine.connect() as conn:
            rows = conn.execute(stmt).fetchall()
            for r in rows:
                results.append({
                    "issue_id": r.issue_id, "site_id": r.site_id, "inspection_round": r.inspection_round,
                    "issue_type": r.issue_type, "issue_text": r.issue_text,
                    "region_headquarters": r.region_headquarters, "project_type": r.project_type,
                    "contractor_name": r.contractor_name, "site_name": r.site_name,
                    "construction_months": r.construction_months, "construction_scale": r.construction_scale,
                    "construction_start_date": r.construction_start_date, "construction_end_date": r.construction_end_date,
                    "construction_cost_krw": r.construction_cost_krw, "regular_workers": r.regular_workers,
                    "progress_rate": r.progress_rate, "responsible_engineer_risk_assessment": r.responsible_engineer_risk_assessment,
                    "tower_crane_installation": r.tower_crane_installation, "is_fatal": r.is_fatal,
                    "num_deaths": r.num_deaths, "num_injuries": r.num_injuries,
                    "similarity": 1 - float(r.distance)
                })
    except Exception as e:
        import traceback
        logger.error(f"❌ Site Vector Search Error: {e}")
        traceback.print_exc()
        
    return results

def execute_sql_query(sql_query, return_dataframe=False):
    """
    Executes a SQL query and returns the results.
    """
    engine = get_sqlalchemy_engine()
    try:
        if return_dataframe:
            df = pd.read_sql_query(text(sql_query), engine)
            return df
        else:
            with engine.connect() as conn:
                result = conn.execute(text(sql_query))
                columns = result.keys()
                rows = result.fetchall()
                
                results = []
                for row in rows:
                    row_dict = {col: val for col, val in zip(columns, row)}
                    results.append(row_dict)
                return results
    except Exception as e:
        logger.error(f"❌ SQL Execution Error: {e}")
        return None

def get_inspector():
    """Returns a SQLAlchemy inspector."""
    engine = get_sqlalchemy_engine()
    return inspect(engine)

# -------------------------------------------------------------------
# Chat History Functions
# -------------------------------------------------------------------
def load_chat_history(tid, max_turns=5):
    """Loads chat history from Couchbase."""
    cb_coll, cluster = get_couchbase_collection("chats")
    
    # Handle Mock Cluster Query
    if isinstance(cluster, MockCluster):
        # Manual filtering for mock data
        all_chats = cb_coll.data.values()
        # Filter by tid and sort by created_at
        filtered = [c for c in all_chats if c['tid'] == tid]
        filtered.sort(key=lambda x: x['created_at'])
        history = [{"role": row["role"], "content": row["content"]} for row in filtered]
        return trim_messages(history, max_turns)

    sql = f'SELECT `role`, content FROM app_db.agentic_app.chats WHERE tid = "{tid}" ORDER BY created_at ASC;'
    try:
        rows = cluster.query(sql, QueryOptions(metrics=False))
        history = [{"role": row["role"], "content": row["content"]} for row in rows]
        return trim_messages(history, max_turns)
    except Exception as e:
        logger.error(f"Error loading history: {e}")
        return []

def save_chat(tid, role, content):
    """Saves a chat message to Couchbase."""
    cb_coll, _ = get_couchbase_collection("chats")
    doc_id = f"chat::{tid}::{uuid.uuid4()}"
    chat_doc = {
        "tid": tid, "role": role, "content": content,
        "created_at": datetime.utcnow().isoformat()
    }
    try:
        cb_coll.upsert(doc_id, chat_doc)
    except Exception as e:
        logger.error(f"Error saving chat: {e}")

# -------------------------------------------------------------------
# User & Task Functions
# -------------------------------------------------------------------
def hash_password(password):
    """Hashes a password using SHA256."""
    return hashlib.sha256(password.encode()).hexdigest()

def create_user(uid, email, password):
    """Creates a new user in Couchbase."""
    cb_coll, _ = get_couchbase_collection("users")
    password_hash = hash_password(password)
    user_doc = {
        "uid": uid,
        "email": email,
        "password_hash": password_hash
    }
    try:
        cb_coll.insert(uid, user_doc)
        return True
    except Exception as e:
        logger.error(f"Error creating user: {e}")
        return False

def authenticate_user(uid, password):
    """Authenticates a user."""
    cb_coll, _ = get_couchbase_collection("users")
    try:
        result = cb_coll.get(uid)
        user_doc = result.content_as[dict]
        if user_doc["password_hash"] == hash_password(password):
            return user_doc
    except Exception as e:
        logger.error(f"Error authenticating user: {e}")
    return None

def create_task(uid, title=None):
    """Creates a new task for a user."""
    cb_coll_tasks, _ = get_couchbase_collection("tasks")
    
    tid = str(uuid.uuid4())
    if not title:
        title = f"New Chat ({datetime.now().strftime('%Y-%m-%d %H:%M')})"
        
    task_doc = {
        "tid": tid,
        "uid": uid,
        "title": title,
        "created_at": datetime.utcnow().isoformat()
    }
    
    try:
        # Create Task Document
        cb_coll_tasks.insert(tid, task_doc)
        return tid, title
    except Exception as e:
        logger.error(f"Error creating task: {e}")
        return None, None

def get_user_tasks(uid):
    """Retrieves tasks for a user."""
    cb_coll, cluster = get_couchbase_collection("tasks")
    
    # Handle Mock Cluster
    if isinstance(cluster, MockCluster):
        all_tasks = cb_coll.data.values()
        filtered = [t for t in all_tasks if t['uid'] == uid]
        return filtered

    sql = f'SELECT tid, title, created_at FROM app_db.agentic_app.tasks WHERE uid = "{uid}" ORDER BY created_at DESC;'
    logger.info(f"🔍 Executing Task Query: {sql}")
    try:
        rows = cluster.query(sql, QueryOptions(metrics=False))
        results = [row for row in rows]
        logger.info(f"✅ Found {len(results)} tasks for user {uid}")
        return results
    except Exception as e:
        logger.error(f"❌ Error getting user tasks: {e}")
        return []

def update_task_title(tid, title):
    """Updates the title of a task."""
    cb_coll, cluster = get_couchbase_collection("tasks")
    
    # Handle Mock Cluster
    if isinstance(cluster, MockCluster):
        if tid in cb_coll.data:
            cb_coll.data[tid]['title'] = title
        return

    try:
        cb_coll.mutate_in(tid, [couchbase.subdocument.upsert("title", title)])
    except Exception as e:
        # Fallback to full doc update if subdoc fails or not supported in this context
        try:
            doc = cb_coll.get(tid).content_as[dict]
            doc['title'] = title
            cb_coll.upsert(tid, doc)
        except Exception as e2:
            logger.error(f"Error updating task title: {e2}")

def delete_task(tid):
    """Deletes a task and its associated chat history."""
    cb_coll_tasks, cluster = get_couchbase_collection("tasks")
    cb_coll_chats, _ = get_couchbase_collection("chats")
    
    # Handle Mock Cluster
    if isinstance(cluster, MockCluster):
        # Delete Task
        if tid in cb_coll_tasks.data:
            del cb_coll_tasks.data[tid]
        
        # Delete Chats
        keys_to_delete = [k for k, v in cb_coll_chats.data.items() if v['tid'] == tid]
        for k in keys_to_delete:
            del cb_coll_chats.data[k]
            
        return True

    try:
        # 1. Delete Task Document
        cb_coll_tasks.remove(tid)
        
        # 2. Delete Associated Chat Documents
        # Note: In production, use N1QL DELETE or Eventing/Functions for cascading delete
        sql = f'SELECT META().id FROM app_db.agentic_app.chats WHERE tid = "{tid}";'
        rows = cluster.query(sql, QueryOptions(metrics=False))
        for row in rows:
            try:
                cb_coll_chats.remove(row['id'])
            except Exception as e:
                logger.error(f"Error deleting chat msg {row['id']}: {e}")
                
        return True
    except Exception as e:
        logger.error(f"Error deleting task: {e}")
        return False

# -------------------------------------------------------------------
# Prompt Management Functions
# -------------------------------------------------------------------
def get_prompt(prompt_id):
    """Retrieves a single prompt from Couchbase."""
    cb_coll, _ = get_couchbase_collection("prompts")
    try:
        result = cb_coll.get(prompt_id)
        return result.content_as[dict]
    except Exception as e:
        logger.error(f"Error getting prompt {prompt_id}: {e}")
        return None

def get_all_prompts():
    """Retrieves all prompts from Couchbase."""
    cb_coll, cluster = get_couchbase_collection("prompts")
    
    # Handle Mock Cluster
    if isinstance(cluster, MockCluster):
        return list(cb_coll.data.values())
    
    sql = 'SELECT META().id as doc_id, p.* FROM app_db.agentic_app.prompts p;'
    try:
        rows = cluster.query(sql, QueryOptions(metrics=False))
        return [row for row in rows]
    except Exception as e:
        logger.error(f"Error getting all prompts: {e}")
        return []

def update_prompt(prompt_id, data):
    """Updates a prompt in Couchbase."""
    cb_coll, _ = get_couchbase_collection("prompts")
    try:
        # Get existing doc first
        existing = cb_coll.get(prompt_id).content_as[dict]
        
        # Update fields
        if "template" in data:
            existing["template"] = data["template"]
        if "description" in data:
            existing["description"] = data["description"]
        if "display_name" in data:
            existing["display_name"] = data["display_name"]
        
        # Update timestamp
        existing["updated_at"] = datetime.utcnow().isoformat()
        existing["version"] = existing.get("version", 1) + 1
        
        # Save
        cb_coll.upsert(prompt_id, existing)
        logger.info(f"✅ Prompt '{prompt_id}' updated successfully")
        return existing
    except Exception as e:
        logger.error(f"Error updating prompt {prompt_id}: {e}")
        return None

def get_prompt_template(prompt_id):
    """Retrieves only the template content of a prompt (for LLM usage)."""
    prompt = get_prompt(prompt_id)
    if prompt:
        return prompt.get("template", "")
    return None

# -------------------------------------------------------------------
# Schema Management Functions
# -------------------------------------------------------------------
def get_schema(schema_id):
    """Retrieves a single schema from Couchbase."""
    cb_coll, _ = get_couchbase_collection("schemas")
    try:
        result = cb_coll.get(schema_id)
        return result.content_as[dict]
    except Exception as e:
        logger.error(f"Error getting schema {schema_id}: {e}")
        return None

def get_all_schemas():
    """Retrieves all schemas from Couchbase."""
    cb_coll, cluster = get_couchbase_collection("schemas")
    
    # Handle Mock Cluster
    if isinstance(cluster, MockCluster):
        return list(cb_coll.data.values())
    
    sql = 'SELECT META().id as doc_id, s.* FROM app_db.agentic_app.schemas s;'
    try:
        rows = cluster.query(sql, QueryOptions(metrics=False))
        return [row for row in rows]
    except Exception as e:
        logger.error(f"Error getting all schemas: {e}")
        return []

def update_schema(schema_id, data):
    """Updates a schema in Couchbase."""
    cb_coll, _ = get_couchbase_collection("schemas")
    try:
        # Get existing doc first
        existing = cb_coll.get(schema_id).content_as[dict]
        
        # Update fields
        if "fields" in data:
            existing["fields"] = data["fields"]
        if "description" in data:
            existing["description"] = data["description"]
        if "display_name" in data:
            existing["display_name"] = data["display_name"]
        
        # Update timestamp
        existing["updated_at"] = datetime.utcnow().isoformat()
        existing["version"] = existing.get("version", 1) + 1
        
        # Save
        cb_coll.upsert(schema_id, existing)
        logger.info(f"✅ Schema '{schema_id}' updated successfully")
        return existing
    except Exception as e:
        logger.error(f"Error updating schema {schema_id}: {e}")
        return None

def get_schema_fields(schema_id):
    """Retrieves only the fields of a schema (for LLM usage)."""
    schema = get_schema(schema_id)
    if schema:
        return schema.get("fields", {})
    return None

