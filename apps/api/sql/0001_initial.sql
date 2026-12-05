BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001

CREATE TABLE news_items (
    url TEXT NOT NULL, 
    url_hash VARCHAR(64) NOT NULL, 
    title TEXT NOT NULL, 
    source VARCHAR NOT NULL, 
    published_at TIMESTAMP WITH TIME ZONE, 
    collected_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    summary TEXT, 
    why_it_matters JSONB, 
    topic_ids UUID[], 
    cluster_id UUID, 
    embedding_id VARCHAR, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    CONSTRAINT pk_news_items PRIMARY KEY (id), 
    CONSTRAINT uq_news_items_url_hash UNIQUE (url_hash)
);

CREATE INDEX ix_news_items_cluster_id ON news_items (cluster_id);

CREATE INDEX ix_news_items_published_at ON news_items (published_at);

CREATE TABLE users (
    id VARCHAR NOT NULL, 
    email VARCHAR NOT NULL, 
    name VARCHAR, 
    plan VARCHAR DEFAULT 'free' NOT NULL, 
    timezone VARCHAR DEFAULT 'UTC' NOT NULL, 
    brief_time TIME WITHOUT TIME ZONE DEFAULT '07:00' NOT NULL, 
    brief_frequency VARCHAR DEFAULT 'daily' NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_users PRIMARY KEY (id)
);

CREATE INDEX ix_users_email ON users (email);

CREATE TYPE book_status AS ENUM ('uploading', 'processing', 'ready', 'failed');

CREATE TABLE books (
    user_id VARCHAR NOT NULL, 
    title VARCHAR NOT NULL, 
    author VARCHAR, 
    file_key VARCHAR NOT NULL, 
    file_size INTEGER, 
    pages_count INTEGER, 
    status book_status DEFAULT 'uploading' NOT NULL, 
    error TEXT, 
    toc JSONB, 
    processing_started_at TIMESTAMP WITH TIME ZONE, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_books PRIMARY KEY (id), 
    CONSTRAINT fk_books_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_books_user_id ON books (user_id);

CREATE TABLE digests (
    user_id VARCHAR NOT NULL, 
    date DATE NOT NULL, 
    item_ids UUID[] NOT NULL, 
    sent_at TIMESTAMP WITH TIME ZONE, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_digests PRIMARY KEY (id), 
    CONSTRAINT fk_digests_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    CONSTRAINT uq_digests_user_date UNIQUE (user_id, date)
);

CREATE INDEX ix_digests_user_id ON digests (user_id);

CREATE TABLE news_feedback (
    user_id VARCHAR NOT NULL, 
    news_item_id UUID NOT NULL, 
    vote SMALLINT NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_news_feedback PRIMARY KEY (user_id, news_item_id), 
    CONSTRAINT fk_news_feedback_news_item_id_news_items FOREIGN KEY(news_item_id) REFERENCES news_items (id) ON DELETE CASCADE, 
    CONSTRAINT fk_news_feedback_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE subscriptions (
    user_id VARCHAR NOT NULL, 
    provider VARCHAR NOT NULL, 
    provider_sub_id VARCHAR NOT NULL, 
    plan VARCHAR NOT NULL, 
    status VARCHAR NOT NULL, 
    renews_at TIMESTAMP WITH TIME ZONE, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_subscriptions PRIMARY KEY (id), 
    CONSTRAINT fk_subscriptions_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    CONSTRAINT uq_subscriptions_provider_sub_id UNIQUE (provider_sub_id)
);

CREATE INDEX ix_subscriptions_user_id ON subscriptions (user_id);

CREATE TABLE topics (
    name VARCHAR NOT NULL, 
    slug VARCHAR NOT NULL, 
    created_by VARCHAR, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    CONSTRAINT pk_topics PRIMARY KEY (id), 
    CONSTRAINT fk_topics_created_by_users FOREIGN KEY(created_by) REFERENCES users (id) ON DELETE CASCADE, 
    CONSTRAINT uq_topics_slug UNIQUE (slug)
);

CREATE TABLE usage (
    user_id VARCHAR NOT NULL, 
    month DATE NOT NULL, 
    questions INTEGER DEFAULT '0' NOT NULL, 
    voice_seconds INTEGER DEFAULT '0' NOT NULL, 
    books_uploaded INTEGER DEFAULT '0' NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    CONSTRAINT pk_usage PRIMARY KEY (id), 
    CONSTRAINT fk_usage_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    CONSTRAINT uq_usage_user_month UNIQUE (user_id, month)
);

CREATE INDEX ix_usage_user_id ON usage (user_id);

CREATE TABLE bookmarks (
    user_id VARCHAR NOT NULL, 
    book_id UUID NOT NULL, 
    page_no INTEGER NOT NULL, 
    label VARCHAR, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_bookmarks PRIMARY KEY (id), 
    CONSTRAINT fk_bookmarks_book_id_books FOREIGN KEY(book_id) REFERENCES books (id) ON DELETE CASCADE, 
    CONSTRAINT fk_bookmarks_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_bookmarks_book_id ON bookmarks (book_id);

CREATE INDEX ix_bookmarks_user_book ON bookmarks (user_id, book_id);

CREATE INDEX ix_bookmarks_user_id ON bookmarks (user_id);

CREATE TABLE chunks (
    book_id UUID NOT NULL, 
    chunk_no INTEGER NOT NULL, 
    pinecone_id VARCHAR NOT NULL, 
    page_start INTEGER NOT NULL, 
    page_end INTEGER NOT NULL, 
    chapter VARCHAR, 
    token_count INTEGER NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    CONSTRAINT pk_chunks PRIMARY KEY (id), 
    CONSTRAINT fk_chunks_book_id_books FOREIGN KEY(book_id) REFERENCES books (id) ON DELETE CASCADE, 
    CONSTRAINT uq_chunks_book_chunk UNIQUE (book_id, chunk_no), 
    CONSTRAINT uq_chunks_pinecone_id UNIQUE (pinecone_id)
);

CREATE INDEX ix_chunks_book_id ON chunks (book_id);

CREATE TABLE conversations (
    user_id VARCHAR NOT NULL, 
    book_id UUID, 
    news_item_id UUID, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_conversations PRIMARY KEY (id), 
    CONSTRAINT fk_conversations_book_id_books FOREIGN KEY(book_id) REFERENCES books (id) ON DELETE CASCADE, 
    CONSTRAINT fk_conversations_news_item_id_news_items FOREIGN KEY(news_item_id) REFERENCES news_items (id) ON DELETE SET NULL, 
    CONSTRAINT fk_conversations_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_conversations_book_id ON conversations (book_id);

CREATE INDEX ix_conversations_user_id ON conversations (user_id);

CREATE TABLE highlights (
    user_id VARCHAR NOT NULL, 
    book_id UUID NOT NULL, 
    page_no INTEGER NOT NULL, 
    text TEXT NOT NULL, 
    note TEXT, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_highlights PRIMARY KEY (id), 
    CONSTRAINT fk_highlights_book_id_books FOREIGN KEY(book_id) REFERENCES books (id) ON DELETE CASCADE, 
    CONSTRAINT fk_highlights_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_highlights_book_id ON highlights (book_id);

CREATE INDEX ix_highlights_user_id ON highlights (user_id);

CREATE TABLE pages (
    book_id UUID NOT NULL, 
    page_no INTEGER NOT NULL, 
    text TEXT DEFAULT '' NOT NULL, 
    has_visuals BOOLEAN DEFAULT 'false' NOT NULL, 
    image_key VARCHAR, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    CONSTRAINT pk_pages PRIMARY KEY (id), 
    CONSTRAINT fk_pages_book_id_books FOREIGN KEY(book_id) REFERENCES books (id) ON DELETE CASCADE, 
    CONSTRAINT uq_pages_book_page UNIQUE (book_id, page_no)
);

CREATE INDEX ix_pages_book_id ON pages (book_id);

CREATE TABLE quiz_items (
    user_id VARCHAR NOT NULL, 
    book_id UUID NOT NULL, 
    chapter VARCHAR, 
    question TEXT NOT NULL, 
    answer TEXT NOT NULL, 
    next_review_at TIMESTAMP WITH TIME ZONE, 
    ease DOUBLE PRECISION DEFAULT '2.5' NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_quiz_items PRIMARY KEY (id), 
    CONSTRAINT fk_quiz_items_book_id_books FOREIGN KEY(book_id) REFERENCES books (id) ON DELETE CASCADE, 
    CONSTRAINT fk_quiz_items_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_quiz_items_book_id ON quiz_items (book_id);

CREATE INDEX ix_quiz_items_next_review_at ON quiz_items (next_review_at);

CREATE INDEX ix_quiz_items_user_id ON quiz_items (user_id);

CREATE TABLE reading_progress (
    user_id VARCHAR NOT NULL, 
    book_id UUID NOT NULL, 
    last_page INTEGER DEFAULT '1' NOT NULL, 
    scroll_position DOUBLE PRECISION DEFAULT '0' NOT NULL, 
    audio_position JSONB, 
    percent DOUBLE PRECISION DEFAULT '0' NOT NULL, 
    device VARCHAR, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_reading_progress PRIMARY KEY (user_id, book_id), 
    CONSTRAINT fk_reading_progress_book_id_books FOREIGN KEY(book_id) REFERENCES books (id) ON DELETE CASCADE, 
    CONSTRAINT fk_reading_progress_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_reading_progress_book_id ON reading_progress (book_id);

CREATE TABLE stuck_points (
    user_id VARCHAR NOT NULL, 
    book_id UUID NOT NULL, 
    page_no INTEGER NOT NULL, 
    question TEXT NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_stuck_points PRIMARY KEY (id), 
    CONSTRAINT fk_stuck_points_book_id_books FOREIGN KEY(book_id) REFERENCES books (id) ON DELETE CASCADE, 
    CONSTRAINT fk_stuck_points_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_stuck_points_book_id ON stuck_points (book_id);

CREATE INDEX ix_stuck_points_user_id ON stuck_points (user_id);

CREATE TABLE user_topics (
    user_id VARCHAR NOT NULL, 
    topic_id UUID NOT NULL, 
    CONSTRAINT pk_user_topics PRIMARY KEY (user_id, topic_id), 
    CONSTRAINT fk_user_topics_topic_id_topics FOREIGN KEY(topic_id) REFERENCES topics (id) ON DELETE CASCADE, 
    CONSTRAINT fk_user_topics_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE messages (
    conversation_id UUID NOT NULL, 
    role VARCHAR NOT NULL, 
    content TEXT NOT NULL, 
    page_ref INTEGER, 
    mode VARCHAR DEFAULT 'text' NOT NULL, 
    citations INTEGER[], 
    tokens INTEGER, 
    feedback SMALLINT, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_messages PRIMARY KEY (id), 
    CONSTRAINT fk_messages_conversation_id_conversations FOREIGN KEY(conversation_id) REFERENCES conversations (id) ON DELETE CASCADE
);

CREATE INDEX ix_messages_conv_created ON messages (conversation_id, created_at);

INSERT INTO topics (name, slug) VALUES ('AI / LLM news', 'ai-llm-news');

INSERT INTO topics (name, slug) VALUES ('New models', 'new-models');

INSERT INTO topics (name, slug) VALUES ('Ad measurement / MMM / incrementality', 'ad-measurement');

INSERT INTO topics (name, slug) VALUES ('Data science methods', 'data-science-methods');

INSERT INTO alembic_version (version_num) VALUES ('0001') RETURNING alembic_version.version_num;

COMMIT;

