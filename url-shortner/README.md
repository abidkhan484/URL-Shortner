# URL Shortener System Design

A URL shortener service like Bitly or TinyURL converts long URLs like `https://myawesomesite.com/long-article-title` into compact links like `https://short.ly/abc1234`. This document outlines the system design for building a scalable, high-performance, and globally distributed URL shortener.

---

## 🔧 Key Requirements

### Functional Requirements
- Convert long URLs to short URLs.
- Redirect from short URLs to the original long URLs.

### Non-Functional Requirements
- **Low Latency**: Fast response for both shortening and redirection.
- **High Availability**: Minimal downtime.
- **Scalability**: Support 1,000 writes/sec and up to 100,000 reads/sec.

### Scale Estimates
- 1,000 URLs/sec → 31.5B/year → 315B in 10 years.
- 7-char short URLs using [A-Za-z0-9] → 3.5T possible combinations.
- ~1KB per URL → 315TB in 10 years.

---

## 🧠 Design Choices

- Unique short URLs per user for identical long URLs.
- RESTful API: POST for creation, GET for redirection.
- **Databases**:
  - SQL (e.g., PostgreSQL) for key management.
  - NoSQL (e.g., DynamoDB) for URL mapping.
- **Caching**: Redis with LRU and TTL policies.
- High-level: Load Balancer → Web Servers → URL Shortener Service → DBs

---

## 🏗️ High-Level Architecture

- **Users** → Load Balancer → Web Servers → URL Shortener Service
- **Key Store (SQL)**: Manages pre-generated short URL IDs.
- **URL Store (NoSQL)**: Stores mappings and metadata.
- **Redis Cache**: For hot URL mappings.

---

## 📡 API Design

### POST /api/urls
- **Request**: `{ "long_url": "https://example.com/very/long/url" }`
- **Response**: `201 Created` with `{ "short_url": "http://short.ly/abc1234" }`

### GET /api/urls/:short_url_id
- **Redirect** to original long URL (301/302).
- **Errors**: `404 Not Found` or `410 Gone` (expired).

---

## 🔑 Key Generation Strategy

### Pre-Generated Keys (SQL)
- Table: `short_url_id VARCHAR(7), used BOOLEAN`
- Lock + mark `used` in ACID transaction.
- Avoids runtime collisions and supports batch inserts.

---

## 🧱 Database Design

### Key Store (SQL - PostgreSQL)
- `short_url_id (PK)`
- `used BOOLEAN`

### URL Store (NoSQL - DynamoDB/Cassandra)
- `short_url_id (PK)`
- `long_url STRING`
- `user_id STRING`
- `created_at TIMESTAMP`
- `metadata MAP`

---

## 📈 Scaling and Availability

- **Horizontal Scaling**: Web + Service layers.
- **Key Store**: Sharded writes, read replicas.
- **URL Store**: NoSQL's built-in sharding.
- **Caching**: Redis + TTL + LRU.
- **HA**: Multi-region, multi-AZ deployments.

---

## ⚡ Low Latency Techniques

- Serve GETs from Redis (<1ms).
- CDN for global edge caching.
- Indexed lookups in both stores.

---

## 🔒 Security Considerations

- Input sanitization.
- HTTPS enforced.
- Rate limiting by IP/user.
- Expiration support for URLs.

---

## 🚀 Growth Strategy

- Shard NoSQL by `short_url_id` range.
- Extend key length (e.g., 8 chars → 217T keys).
- Monitor with Prometheus + Grafana.

---

Built to scale from day one, this system prioritizes performance, simplicity, and extensibility.
