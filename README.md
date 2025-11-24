Serverless Recipe Recommendation Engine  
Tools Used: AWS Lambda, API Gateway, S3, CloudFront, Python, SQLite, JavaScript

**Live Demo:** https://d33psjmyac53it.cloudfront.net/

Summary: This is a full stack serverless recipe recommendation model designed for users to 
input their ingredients, allergies, and ideal preparation time. With these parameters, the scoring model uses fuzzy matching and weighed parameters to parse through a SQLite database of over 1700 recipes from budgetbytes.com and provide the top 20 best matched recipes. The entire application is deployed on a fully serverless AWS architecture using Lambda, API Gateway, S3, and CloudFront, delivering real-time, scalable, low-cost recommendations through a responsive HTML/JavaScript frontend.

Features:
- Fuzzy ingredient matching  
- Allergy filtering  
- Missing-ingredient cost estimation, derived from BudgetBytes  
- Total time comparison  
- Weighted scoring model:
  - 45% ingredient utilization  
  - 25% recipe coverage  
  - 15% time score  
  - 15% missing cost 

Dataset and Backend:
- 1,700+ recipes stored in a SQLite database  
- Database stored in S3, loaded into Lambda at runtime  
- Queries run serverlessly

Frontend
- Simple, clean HTML/JS interface  
- Users can:
  - Enter ingredients  
  - Add allergies  
  - Set max cook time  
  - Click any recipe to see:
    - Ingredients
    - Missing cost breakdown
    - Step-by-step instructions
    - Original recipe URL
  - Return and view any other recommended recipe

File Summary
- lambda/
  - lambda_function.py --> The AWS Lambda backend that loads the SQLite database from S3 and runs the fuzzy-matching, allergy filtering, and weighted scoring logic to generate recipe recommendations or fetch detailed recipe information.
- database/
  - schema.md --> Documentation of the SQLite database schema describing table structures for recipes and ingredients
- local_phase/
  - scraper.py --> Scrapes each recipe URL to extract ingredients, instructions, and metadata such as cost
  - crawler.py --> Collects all recipe URLs from BudgetBytes.com as input for scraping
  - database.py --> Builds and populates the SQLite database (recipes.db) from scraped recipe data
  - recommender.py --> Local version of the recommendation logic used for testing before AWS deployment
  