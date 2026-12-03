"""
Medium Publisher Integration
Handles publishing articles to Medium.com
"""

import requests
import json
import os
from typing import Dict, Any, Optional
import structlog
from datetime import datetime

logger = structlog.get_logger()

class MediumPublisher:
    """Handles Medium.com API integration for article publishing"""
    
    def __init__(self):
        self.base_url = "https://api.medium.com/v1"
        self.access_token = os.getenv("MEDIUM_ACCESS_TOKEN")
        self.user_id = None
        
    async def authenticate(self) -> bool:
        """Authenticate with Medium API"""
        if not self.access_token:
            logger.error("Medium access token not found in environment variables")
            return False
            
        try:
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
            
            response = requests.get(f"{self.base_url}/me", headers=headers, timeout=30)
            
            if response.status_code == 200:
                user_data = response.json()
                self.user_id = user_data.get("data", {}).get("id")
                logger.info(f"Successfully authenticated with Medium. User ID: {self.user_id}")
                return True
            else:
                logger.error(f"Medium authentication failed: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Error authenticating with Medium: {str(e)}")
            return False
    
    async def publish_article(self, article: Dict[str, Any], publish_status: str = "public") -> Dict[str, Any]:
        """Publish article to Medium"""
        if not self.user_id and not await self.authenticate():
            raise Exception("Failed to authenticate with Medium")
            
        try:
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
            
            # Prepare article content
            payload = {
                "title": article.get("title", "Untitled Article"),
                "contentFormat": "markdown",
                "content": article.get("content", ""),
                "tags": article.get("tags", []),
                "publishStatus": publish_status,
                "license": "all-rights-reserved"
            }
            
            # Add canonical URL if provided
            if article.get("canonical_url"):
                payload["canonicalUrl"] = article["canonical_url"]
                
            response = requests.post(
                f"{self.base_url}/users/{self.user_id}/posts",
                headers=headers,
                json=payload,
                timeout=30,
            )
            
            if response.status_code in [200, 201]:
                result = response.json()
                logger.info(f"Article published successfully: {result.get('data', {}).get('url')}")
                return {
                    "success": True,
                    "url": result.get("data", {}).get("url"),
                    "id": result.get("data", {}).get("id"),
                    "published_at": result.get("data", {}).get("publishedAt")
                }
            else:
                error_msg = f"Failed to publish article: {response.status_code} - {response.text}"
                logger.error(error_msg)
                return {
                    "success": False,
                    "error": error_msg
                }
                
        except Exception as e:
            error_msg = f"Error publishing to Medium: {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": error_msg
            }
    
    async def upload_image(self, image_bytes: bytes, filename: str = "cover.png",
                           mime: str = "image/png") -> Optional[str]:
        """Upload an image to Medium and return its hosted URL (None on failure)."""
        if not self.access_token:
            return None
        response = requests.post(
            f"{self.base_url}/images",
            headers={"Authorization": f"Bearer {self.access_token}", "Accept": "application/json"},
            files={"image": (filename, image_bytes, mime)},
            timeout=60,
        )
        if response.status_code in [200, 201]:
            return response.json().get("data", {}).get("url")
        logger.error(f"Medium image upload failed: {response.status_code} - {response.text[:300]}")
        return None

    async def get_user_publications(self) -> list:
        """Get list of user's Medium publications"""
        if not self.user_id and not await self.authenticate():
            return []
            
        try:
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "Accept": "application/json"
            }
            
            response = requests.get(
                f"{self.base_url}/users/{self.user_id}/publications",
                headers=headers,
                timeout=30,
            )
            
            if response.status_code == 200:
                return response.json().get("data", [])
            else:
                logger.error(f"Failed to get publications: {response.status_code}")
                return []
                
        except Exception as e:
            logger.error(f"Error getting publications: {str(e)}")
            return []
    
    async def publish_to_publication(self, article: Dict[str, Any], publication_id: str) -> Dict[str, Any]:
        """Publish article to a specific Medium publication"""
        if not self.user_id and not await self.authenticate():
            raise Exception("Failed to authenticate with Medium")
            
        try:
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
            
            payload = {
                "title": article.get("title", "Untitled Article"),
                "contentFormat": "markdown",
                "content": article.get("content", ""),
                "tags": article.get("tags", []),
                "publishStatus": "draft",  # Usually start as draft for publications
                "license": "all-rights-reserved"
            }
            
            response = requests.post(
                f"{self.base_url}/publications/{publication_id}/posts",
                headers=headers,
                json=payload,
                timeout=30,
            )
            
            if response.status_code in [200, 201]:
                result = response.json()
                logger.info(f"Article submitted to publication: {result.get('data', {}).get('url')}")
                return {
                    "success": True,
                    "url": result.get("data", {}).get("url"),
                    "id": result.get("data", {}).get("id"),
                    "published_at": result.get("data", {}).get("publishedAt")
                }
            else:
                error_msg = f"Failed to publish to publication: {response.status_code} - {response.text}"
                logger.error(error_msg)
                return {
                    "success": False,
                    "error": error_msg
                }
                
        except Exception as e:
            error_msg = f"Error publishing to publication: {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": error_msg
            }

# Example usage
async def test_medium_publisher():
    """Test Medium publisher functionality"""
    publisher = MediumPublisher()
    
    # Test authentication
    if await publisher.authenticate():
        print("Medium authentication successful!")
        
        # Test publishing
        article = {
            "title": "Test Article from Hemist AI",
            "content": "# Test Article\n\nThis is a test article published from Hemist AI system.",
            "tags": ["ai", "automation", "research"]
        }
        
        result = await publisher.publish_article(article, publish_status="draft")
        if result["success"]:
            print(f"Article published: {result['url']}")
