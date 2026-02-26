"""
Search service for Modish Mix Store Backend using Elasticsearch
"""

import json
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from elasticsearch import AsyncElasticsearch, NotFoundError
from app.core.config import settings
from app.core.logging import get_logger
from app.models.product import Product, Category
from app.schemas.product import ProductResponse

logger = get_logger(__name__)

class SearchService:
    """Elasticsearch service for product search and indexing"""
    
    def __init__(self):
        self.es = AsyncElasticsearch([settings.ELASTICSEARCH_URL])
        self.index_name = "modish_products"
        self.index_settings = {
            "settings": {
                "number_of_shards": 1,
                "number_of_replicas": 0,
                "analysis": {
                    "analyzer": {
                        "swahili_analyzer": {
                            "type": "custom",
                            "tokenizer": "standard",
                            "filter": ["lowercase", "swahili_stop", "swahili_stemmer"]
                        },
                        "english_analyzer": {
                            "type": "custom",
                            "tokenizer": "standard",
                            "filter": ["lowercase", "english_stop", "english_stemmer"]
                        }
                    },
                    "filter": {
                        "swahili_stop": {
                            "type": "stop",
                            "stopwords": ["na", "ya", "wa", "ni", "kwa", "hata", "lakini", "au", "ama"]
                        },
                        "swahili_stemmer": {
                            "type": "stemmer",
                            "language": "arabic"
                        },
                        "english_stop": {
                            "type": "stop",
                            "stopwords": "_english_"
                        },
                        "english_stemmer": {
                            "type": "stemmer",
                            "language": "english"
                        }
                    }
                }
            },
            "mappings": {
                "properties": {
                    "id": {"type": "integer"},
                    "sku": {"type": "keyword"},
                    "slug": {"type": "keyword"},
                    "name_suggest": {"type": "completion"},
                    "name": {
                        "type": "text",
                        "analyzer": "swahili_analyzer",
                        "fields": {
                            "english": {"type": "text", "analyzer": "english_analyzer"},
                            "keyword": {"type": "keyword"}
                        }
                    },
                    "description": {
                        "type": "text",
                        "analyzer": "swahili_analyzer",
                        "fields": {
                            "english": {"type": "text", "analyzer": "english_analyzer"}
                        }
                    },
                    "price": {"type": "float"},
                    "currency": {"type": "keyword"},
                    "category_id": {"type": "integer"},
                    "category_name": {"type": "text", "analyzer": "swahili_analyzer"},
                    "category_slug": {"type": "keyword"},
                    "brand": {
                        "type": "text",
                        "analyzer": "swahili_analyzer",
                        "fields": {
                            "keyword": {"type": "keyword"}
                        }
                    },
                    "status": {"type": "keyword"},
                    "is_active": {"type": "boolean"},
                    "tags": {"type": "keyword"},
                    "attributes": {"type": "object", "dynamic": True},
                    "rating": {"type": "float"},
                    "review_count": {"type": "integer"},
                    "created_at": {"type": "date"},
                    "updated_at": {"type": "date"},
                    "location": {"type": "geo_point"},
                    "popularity_score": {"type": "float"}
                }
            }
        }
    
    async def create_index(self) -> bool:
        """Create the products index with proper mappings"""
        try:
            # Check if index exists
            if not await self.es.indices.exists(index=self.index_name):
                await self.es.indices.create(
                    index=self.index_name,
                    body=self.index_settings
                )
                logger.info(f"Created Elasticsearch index: {self.index_name}")
            return True
        except Exception as e:
            logger.error(f"Error creating index: {e}")
            return False

    async def ensure_index_exists(self) -> bool:
        """Ensure the search index exists before search/suggest operations."""
        try:
            exists = await self.es.indices.exists(index=self.index_name)
            if exists:
                return True
            logger.warning(f"Search index missing; creating index: {self.index_name}")
            return await self.create_index()
        except Exception as e:
            logger.error(f"Error ensuring search index exists: {e}")
            return False
    
    async def index_product(self, product: Product, category: Optional[Category] = None) -> bool:
        """Index a single product in Elasticsearch"""
        try:
            # Prepare document for indexing
            doc = {
                "id": product.id,
                "sku": product.sku,
                "slug": product.slug,
                "name_suggest": {"input": [product.name]},
                "name": product.name,
                "description": product.description or "",
                "price": float(product.price),
                "currency": product.currency,
                "category_id": product.category_id,
                "category_name": category.name if category else "",
                "category_slug": category.slug if category else "",
                "brand": product.brand or "",
                "status": product.status,
                "is_active": product.is_active,
                "tags": [],  # Will be populated later
                "attributes": {},  # Will be populated later
                "rating": 0.0,  # Will be updated from reviews
                "review_count": 0,  # Will be updated from reviews
                "created_at": product.created_at.isoformat() if product.created_at else None,
                "updated_at": product.updated_at.isoformat() if product.updated_at else None,
                "popularity_score": 0.0  # Will be calculated based on views, sales, etc.
            }
            
            await self.es.index(
                index=self.index_name,
                id=product.id,
                body=doc
            )
            
            logger.info(f"Indexed product {product.id} in Elasticsearch")
            return True
            
        except Exception as e:
            logger.error(f"Error indexing product {product.id}: {e}")
            return False
    
    async def bulk_index_products(self, products: List[Tuple[Product, Optional[Category]]]) -> bool:
        """Bulk index multiple products"""
        try:
            actions = []
            for product, category in products:
                doc = {
                    "id": product.id,
                    "sku": product.sku,
                    "slug": product.slug,
                    "name_suggest": {"input": [product.name]},
                    "name": product.name,
                    "description": product.description or "",
                    "price": float(product.price),
                    "currency": product.currency,
                    "category_id": product.category_id,
                    "category_name": category.name if category else "",
                    "category_slug": category.slug if category else "",
                    "brand": product.brand or "",
                    "status": product.status,
                    "is_active": product.is_active,
                    "tags": [],
                    "attributes": {},
                    "rating": 0.0,
                    "review_count": 0,
                    "created_at": product.created_at.isoformat() if product.created_at else None,
                    "updated_at": product.updated_at.isoformat() if product.updated_at else None,
                    "popularity_score": 0.0
                }
                
                actions.append({
                    "_index": self.index_name,
                    "_id": product.id,
                    "_source": doc
                })
            
            if actions:
                from elasticsearch.helpers import async_bulk
                success, failed = await async_bulk(self.es, actions, chunk_size=100)
                logger.info(f"Bulk indexed {success} products, {len(failed)} failed")
                return len(failed) == 0
            
            return True
            
        except Exception as e:
            logger.error(f"Error in bulk indexing: {e}")
            return False
    
    async def search_products(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None,
        sort_by: str = "relevance",
        page: int = 1,
        page_size: int = 20,
        language: str = "en"
    ) -> Tuple[List[Dict[str, Any]], int]:
        """Search products with advanced filtering and sorting"""
        try:
            # Build search query
            search_body = {
                "query": {
                    "bool": {
                        "must": [
                            {
                                "multi_match": {
                                    "query": query,
                                    "fields": [
                                        "name^3",  # Name has highest weight
                                        "name.english^2.5",
                                        "description^2",
                                        "description.english^1.5",
                                        "brand^1.5",
                                        "category_name^1"
                                    ],
                                    "type": "best_fields",
                                    "fuzziness": "AUTO"
                                }
                            }
                        ],
                        "filter": [
                            {"term": {"is_active": True}},
                            {"term": {"status": "active"}}
                        ]
                    }
                },
                "highlight": {
                    "fields": {
                        "name": {"pre_tags": ["<mark>"], "post_tags": ["</mark>"]},
                        "description": {"pre_tags": ["<mark>"], "post_tags": ["</mark>"]}
                    }
                },
                "aggs": {
                    "categories": {
                        "terms": {"field": "category_slug", "size": 20}
                    },
                    "brands": {
                        "terms": {"field": "brand.keyword", "size": 20}
                    },
                    "price_ranges": {
                        "range": {
                            "field": "price",
                            "ranges": [
                                {"from": 0, "to": 1000},
                                {"from": 1000, "to": 5000},
                                {"from": 5000, "to": 10000},
                                {"from": 10000}
                            ]
                        }
                    }
                }
            }
            
            # Add filters
            if filters:
                if filters.get("category_id"):
                    search_body["query"]["bool"]["filter"].append(
                        {"term": {"category_id": filters["category_id"]}}
                    )
                
                if filters.get("brand"):
                    search_body["query"]["bool"]["filter"].append(
                        {"term": {"brand.keyword": filters["brand"]}}
                    )
                
                if filters.get("min_price") is not None:
                    search_body["query"]["bool"]["filter"].append(
                        {"range": {"price": {"gte": filters["min_price"]}}}
                    )
                
                if filters.get("max_price") is not None:
                    search_body["query"]["bool"]["filter"].append(
                        {"range": {"price": {"lte": filters["max_price"]}}}
                    )
                
                if filters.get("currency"):
                    search_body["query"]["bool"]["filter"].append(
                        {"term": {"currency": filters["currency"]}}
                    )
            
            # Add sorting
            if sort_by == "price_low":
                search_body["sort"] = [{"price": {"order": "asc"}}]
            elif sort_by == "price_high":
                search_body["sort"] = [{"price": {"order": "desc"}}]
            elif sort_by == "newest":
                search_body["sort"] = [{"created_at": {"order": "desc"}}]
            elif sort_by == "rating":
                search_body["sort"] = [{"rating": {"order": "desc"}}]
            elif sort_by == "popularity":
                search_body["sort"] = [{"popularity_score": {"order": "desc"}}]
            else:  # relevance (default)
                pass
            
            # Add pagination
            search_body["from"] = (page - 1) * page_size
            search_body["size"] = page_size
            
            # Execute search (auto-create missing index once and retry)
            try:
                response = await self.es.search(
                    index=self.index_name,
                    body=search_body
                )
            except NotFoundError:
                logger.warning(f"Search index not found during product search; attempting auto-create: {self.index_name}")
                created = await self.ensure_index_exists()
                if not created:
                    return [], 0
                response = await self.es.search(
                    index=self.index_name,
                    body=search_body
                )
            
            # Process results
            hits = response["hits"]["hits"]
            total = response["hits"]["total"]["value"]
            
            results = []
            for hit in hits:
                result = hit["_source"].copy()
                result["score"] = hit["_score"]
                
                # Add highlights
                if "highlight" in hit:
                    result["highlights"] = hit["highlight"]
                
                results.append(result)
            
            return results, total
            
        except Exception as e:
            logger.error(f"Error searching products: {e}")
            return [], 0
    
    async def suggest_products(self, query: str, size: int = 5) -> List[str]:
        """Get product suggestions based on search query"""
        try:
            search_body = {
                "suggest": {
                    "product_suggestions": {
                        "prefix": query,
                        "completion": {
                            "field": "name_suggest",
                            "size": size,
                            "skip_duplicates": True
                        }
                    }
                }
            }
            
            try:
                response = await self.es.search(
                    index=self.index_name,
                    body=search_body
                )
            except NotFoundError:
                logger.warning(f"Search index not found during suggestions; attempting auto-create: {self.index_name}")
                created = await self.ensure_index_exists()
                if not created:
                    return []
                response = await self.es.search(
                    index=self.index_name,
                    body=search_body
                )
            
            suggestions = []
            for suggestion in response["suggest"]["product_suggestions"][0]["options"]:
                suggestions.append(suggestion["text"])
            
            return suggestions
            
        except Exception as e:
            logger.error(f"Error getting suggestions: {e}")
            return []
    
    async def update_product_rating(self, product_id: int, rating: float, review_count: int) -> bool:
        """Update product rating and review count in search index"""
        try:
            await self.es.update(
                index=self.index_name,
                id=product_id,
                body={
                    "doc": {
                        "rating": rating,
                        "review_count": review_count
                    }
                }
            )
            return True
        except Exception as e:
            logger.error(f"Error updating product rating: {e}")
            return False
    
    async def delete_product(self, product_id: int) -> bool:
        """Remove product from search index"""
        try:
            await self.es.delete(index=self.index_name, id=product_id)
            logger.info(f"Deleted product {product_id} from search index")
            return True
        except NotFoundError:
            logger.warning(f"Product {product_id} not found in search index")
            return True
        except Exception as e:
            logger.error(f"Error deleting product {product_id}: {e}")
            return False
    
    async def reindex_all_products(self, products: List[Tuple[Product, Optional[Category]]]) -> bool:
        """Reindex all products (useful for initial setup or after schema changes)"""
        try:
            # Delete existing index
            if await self.es.indices.exists(index=self.index_name):
                await self.es.indices.delete(index=self.index_name)
                logger.info("Deleted existing search index")
            
            # Recreate index
            await self.create_index()
            
            # Bulk index all products
            success = await self.bulk_index_products(products)
            
            if success:
                logger.info("Successfully reindexed all products")
            else:
                logger.error("Failed to reindex some products")
            
            return success
            
        except Exception as e:
            logger.error(f"Error during reindex: {e}")
            return False
    
    async def get_search_analytics(self) -> Dict[str, Any]:
        """Get search analytics and insights"""
        try:
            # Get index stats
            stats = await self.es.indices.stats(index=self.index_name)
            
            # Get search count (approximate)
            search_count = stats["indices"][self.index_name]["total"]["search"]["query_total"]
            
            # Get popular search terms (would need to implement search logging)
            popular_searches = []  # TODO: Implement search term tracking
            
            return {
                "total_documents": stats["indices"][self.index_name]["total"]["docs"]["count"],
                "index_size_bytes": stats["indices"][self.index_name]["total"]["store"]["size_in_bytes"],
                "search_count": search_count,
                "popular_searches": popular_searches
            }
            
        except Exception as e:
            logger.error(f"Error getting search analytics: {e}")
            return {}
    
    async def close(self):
        """Close Elasticsearch connection"""
        await self.es.close()

# Global search service instance
search_service = SearchService()
