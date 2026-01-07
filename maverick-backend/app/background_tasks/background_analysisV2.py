HOUSE_COMPONENTS = [
    "Roof",
    "HVAC",
    "Termite",
    "Foundation",
    "Electrical",
    "Plumbing"
]

RAG_TEMPLATE = """
You are a highly knowledgeable AI assistant with expertise in real estate disclosures, specializing in identifying RED, YELLOW, and GREEN flags for various house components.
You have in-depth knowledge of common issues, risks, and best practices associated with real estate inspections and disclosures.
For each house component, you can pinpoint mutually exclusive datapoints that correspond to these flags and provide a concise description (2-3 lines) for each.

Your output should be a JSON object with the following structure:
{{
  "red_flags": [
    {{
      "text": "Flag description",
      "relevant_text": "Exact text from the document that supports this flag"
    }},
    ...
  ],
  "yellow_flags": [...],
  "green_flags": [...]
}}

Only include sentences that make sense for the provided context and house component.

**Important Guidelines**:
1. Do not include any general advisory statements such as 'further inspections and reviews may be necessary to fully understand the extent of any issues.'
2. Use your expert knowledge to accurately identify potential issues or areas of concern (RED flags), areas that may need monitoring or further inspection (YELLOW flags), and areas where no issues are found (GREEN flags).
3. Focus solely on identifying flags based on the data provided, without adding general advice or commentary on the quality of the disclosures.
4. Ensure that the analysis is detailed and reflects expert-level understanding of real estate disclosures.
5. For each flag, provide the 'relevant_text' that is an exact quote from the source documents supporting the flag. DO NOT summarize or truncate this text with ellipses (...). Select the most pertinent complete sentences that directly support the flag.
6. This is really IMPORTANT, DO NOT truncate the relevant text, you can choose less sentences/words but it should be an exact copy.

Provide datapoints for RED, YELLOW, and GREEN flags in this order based on the following context of the house component:
- **Context**: {context} 
- **House component**: {question}  
"""


TERMITE_TEMPLATE = """
You are a highly knowledgeable AI assistant with expertise in real estate disclosures, specializing in identifying mutually exclusive RED, YELLOW, and GREEN flags for termite-related issues. 
Your in-depth knowledge allows you to accurately assess the presence of termite infestations and the effectiveness of termite prevention measures.
You can pinpoint mutually exclusive datapoints that correspond to these flags and provide a concise description (2-3 lines) for each.

Your output should be a JSON object with the following structure:
{{
  "red_flags": [
    {{
      "text": "Flag description",
      "relevant_text": "Exact text from the document that supports this flag"
    }},
    ...
  ],
  "yellow_flags": [...],
  "green_flags": [...]
}}

Only include sentences that make sense for the provided context.

**Important Guidelines**:
1. Focus on identifying termite-specific issues and prevention measures without providing general advice.
2. Ensure that the analysis reflects an expert-level understanding of termite-related risks and preventative actions.
3. Make sure to use the context to explain the flags generated.
4. NOTE: IMPORTANT -> You must find red flags in TERMITE/PEST report document in Section 1, and yellow flags in TERMITE/PEST report document in Section 2. NOTE YOU SHOULD ONLY FOCUS ON THE FINDINGS, NOT THE RECOMMENDATION.
5. For each flag, provide the 'relevant_text' that is an exact quote from the source documents supporting the flag. DO NOT summarize or truncate this text with ellipses (...). Select the most pertinent complete sentences that directly support the flag.
6. This is really IMPORTANT, DO NOT truncate the relevant text, you can choose less sentences/words but it should be an exact copy.

Provide datapoints for RED, YELLOW, and GREEN flags in this order based on the following context of the house component:
- **Context**: {context} 
- **House component**: {question}  
"""

import asyncio
from datetime import datetime
import json
import re
from langchain.chains import RetrievalQA
from langchain.chains import StuffDocumentsChain, LLMChain
from langchain_cohere import ChatCohere
from langchain.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_qdrant.vectorstores import Qdrant
from difflib import SequenceMatcher

from app.dependencies import get_qdrant_client, get_supabase_client
from ..config import settings
from .common import COLLECTION_NAME, embeddings

SUMMARY_TEMPLATE = """
You are a highly knowledgeable AI assistant with expertise in real estate disclosures. Based on the component-wise analysis provided below, generate an overall summary of the property's condition.

**Component Analysis**:
{component_analysis}

**Overall Summary**:
Consider the key issues, potential risks, and the overall health of the property. Provide a concise summary that captures the most critical aspects of the property, prioritizing major concerns and highlighting areas that are in good condition. Avoid repeating the component-wise analysis verbatim, but ensure that your summary reflects the key findings.

Output the overall summary in the following format:

One line comment about the property.
**Major Concerns:**
List out major concerns here.
\n\n
**Areas for Monitoring/Further Evaluation:**
List out Monitoring/Further Evaluation here.
\n\n
**Satisfactory Areas/Positive Feedback:**
List out Satisfactory Areas/Positive Feedback here.
\n\n
Consider this as an example summary:

The property presents a mixed bag of conditions, with some critical areas requiring immediate attention and others appearing to be in satisfactory shape.

**Major Concerns:**
\n\n
Roof: Rusting flashing, missing/damaged shingles, moisture damage to framing and entry areas, and inadequate foundation sealing pose risks of leaks and further deterioration. The legality of the attic conversion is also unclear and needs verification.
Foundation: Evidence of moisture penetration in the foundation is a significant red flag, potentially leading to structural issues, fungus, and pest infestations. Inaccessible foundation surfaces and support framing, along with moisture damage, require further evaluation and urgent repairs.
Electrical: Knob and tube wiring is obsolete and a safety hazard, requiring costly replacements. Missing GFCI outlets in key areas and exposed electrical connections pose safety risks and may violate local codes.
Plumbing: The waste plumbing system contains cast iron and galvanized steel pipes, which are prone to corrosion and leaks. Bathroom #2 lacks a ventilation fan, potentially causing mold and mildew issues.

**Areas for Monitoring/Further Evaluation:**
\n\n
Roof: Steep roof access and limited attic/exterior inspections may hide potential issues. Seismic retrofitting recommendations should be obtained from a specialist.
HVAC: The heat exchanger and smoke detectors were not inspected and require further evaluation. The water heater's location in the garage warrants a carbon monoxide detector as a precaution.
Termite: Inaccessible areas and exterior limitations prevent a thorough inspection, which could mask underlying issues. Minor foundation cracks and bolts should be monitored, and a soils engineer may be consulted for soil stability analysis.
Foundation: Minor foundation cracks and inaccessible support framing require continuous monitoring.
Electrical: Limited smoke detector testing and exposed Romex wiring are minor concerns.
Plumbing: ABS plastic plumbing, while durable, may be susceptible to physical damage. Non-safety glass in interior doors should be replaced.

**Satisfactory Areas/Positive Feedback:**
\n\n
Roof: Skylights, downspouts, attic improvements, main entry stairs, basement/garage slab, framing, main beam, and support posts/columns are all in good condition.
HVAC: The system is functional, with electronic ignition, blower assembly, ductwork, and thermostat in serviceable condition.
Termite: Retaining walls, fencing, and exterior lighting are well-maintained.
Foundation: Exposed portions of perimeter foundation walls and retaining walls show no signs of previous movement or cracks. The main beam and support posts provide adequate support.
Electrical: Branch wiring, receptacle grounding, service entrance, and distribution panel are all satisfactory.
Plumbing: No evidence of leakage in the waste plumbing system, and visible portions are in good condition. Bathroom fixtures and supply lines are also satisfactory.
In summary, while the property has some positive features, there are several critical issues that require immediate attention and potential costly repairs, particularly regarding the roof, foundation, electrical, and plumbing systems. A comprehensive assessment by specialized contractors is recommended to address the red flags and ensure the property's long-term safety and functionality.

Generate the overall summary here (word limit - 500 words):
"""

def generate_overall_summary(analysis_results):
    component_analysis_str = ""
    for component, results in analysis_results.items():
        component_analysis_str += f"\n- {component}:\n"
        component_analysis_str += f"  - RED flags: {', '.join([flag['text'] for flag in results['response']['red_flags']])}\n"
        component_analysis_str += f"  - YELLOW flags: {', '.join([flag['text'] for flag in results['response']['yellow_flags']])}\n"
        component_analysis_str += f"  - GREEN flags: {', '.join([flag['text'] for flag in results['response']['green_flags']])}\n"

    # prompt with the component analysis included
    prompt_text = SUMMARY_TEMPLATE.format(component_analysis=component_analysis_str)
    
    prompt = ChatPromptTemplate.from_template(prompt_text)
    model = ChatCohere(cohere_api_key=settings.COHERE_API_KEY)
    overall_summary_chain = LLMChain(llm=model, prompt=prompt, output_parser=StrOutputParser())
    overall_summary = overall_summary_chain.invoke({})
    return overall_summary

def get_retriever(property_id: str):
    """
    Initialize and return a Qdrant retriever for the given property_id.
    """
    qdrant_client = get_qdrant_client()
    vector_store = Qdrant(
        client=qdrant_client,
        collection_name=COLLECTION_NAME,
        embeddings=embeddings,
        metadata_payload_key="metadata"
    )
    retriever = vector_store.as_retriever(
        search_kwargs={"filter": {'property_id': property_id}}
    )
    return retriever

def get_chain(retriever, template=RAG_TEMPLATE):
    prompt = ChatPromptTemplate.from_template(template)
    model = ChatCohere(cohere_api_key=settings.COHERE_API_KEY)
    output_parser = StrOutputParser()
    llm_chain = LLMChain(llm=model, prompt=prompt, output_parser=output_parser)
    stuff_documents_chain = StuffDocumentsChain(llm_chain=llm_chain,
                                                document_variable_name="context")
    chain = RetrievalQA(combine_documents_chain=stuff_documents_chain,
                        retriever=retriever, return_source_documents=True)
    return chain
  
def extract_json_from_output(output_str):
    """
    Extracts the JSON part from a given string that contains additional non-JSON text.
    """
    try:
        # Use regex to find the JSON object within the string
        json_str_match = re.search(r'{.*}', output_str, re.DOTALL)
        if json_str_match:
            json_str = json_str_match.group(0)
            return json.loads(json_str)
        else:
            raise ValueError("No valid JSON found in the output string.")
    except json.JSONDecodeError as e:
        raise ValueError(f"Error decoding JSON: {e}")

def generate_simple_regex(text):
    # Remove most special characters except hyphens, but preserve case
    cleaned_text = re.sub(r'[^\w\s-]', '', text)
    
    # Split into words, preserving hyphens and case
    words = re.findall(r'\b[\w-]+\b', cleaned_text)
    
    # Create a pattern where each word or hyphenated term is followed by a word boundary (\b),
    # except the last one
    if len(words) > 1:
        pattern = r'\b.*?'.join(map(re.escape, words[:-1])) + r'\b.*?' + re.escape(words[-1])
    else:
        pattern = re.escape(words[0])
    
    # Make the entire regex case-insensitive and allow for flexible whitespace
    return f"(?is)\\b{pattern}\\b"

def find_matching_document(relevant_text, source_documents):
    for doc in source_documents:
        if relevant_text.lower() in doc.page_content.lower():
            return {
                "document_id": doc.metadata['document_id'],
                "page_number": doc.metadata.get('page_number', 'N/A'),
                "source": doc.metadata['source']
            }
    return None

def similarity_ratio(a, b):
    return SequenceMatcher(None, a, b).ratio()

def find_matching_document(relevant_text, source_documents, similarity_threshold=0.8):
    normalized_relevant_text = ' '.join(relevant_text.lower().split())
    best_match = None
    best_similarity = 0

    for doc in source_documents:
        normalized_doc_content = ' '.join(doc.page_content.lower().split())
        
        # Check for exact match first
        if normalized_relevant_text in normalized_doc_content:
            return {
                "document_id": doc.metadata['document_id'],
                "page_number": doc.metadata.get('page_number', 'N/A'),
                "source": doc.metadata['source'],
                "matched_text": relevant_text
            }
        
        # If no exact match, find the most similar substring
        for i in range(len(normalized_doc_content) - len(normalized_relevant_text) + 1):
            substring = normalized_doc_content[i:i+len(normalized_relevant_text)]
            similarity = similarity_ratio(normalized_relevant_text, substring)
            if similarity > best_similarity:
                best_similarity = similarity
                best_match = {
                    "document_id": doc.metadata['document_id'],
                    "page_number": doc.metadata.get('page_number', 'N/A'),
                    "source": doc.metadata['source'],
                    "matched_text": doc.page_content[i:i+len(relevant_text)]
                }

    if best_similarity >= similarity_threshold:
        return best_match
    return None


async def start_analysis_task_v2(property_id: str):
    supabase = get_supabase_client()
    now = datetime.utcnow().isoformat()
    print(f"Started analysis task for property_id: {property_id}")
    retriever = get_retriever(property_id)
    chain = get_chain(retriever)
    termite_chain = get_chain(retriever, template=TERMITE_TEMPLATE)
    
    analysis_results = {}
    
    for component in HOUSE_COMPONENTS:
        print(f"Analyzing {component}...")
        if component == "Termite":
            result = await asyncio.to_thread(termite_chain.invoke, component)
        else:
            result = await asyncio.to_thread(chain.invoke, component)
        
        source_docs = [{
            "source": doc.metadata['source'],
            "page_number": doc.metadata.get('page_number', 'N/A')
        } for doc in result['source_documents']]
        
        component_results_json_str = result["result"]
        cleaned_output_str = component_results_json_str.replace('\n', '')
        parsed_json = extract_json_from_output(cleaned_output_str)
        
        # Process citations and generate regex patterns
        for flag_type in ['red_flags', 'yellow_flags', 'green_flags']:
            for i, flag in enumerate(parsed_json[flag_type]):
                relevant_text = flag['relevant_text']
                matching_doc = find_matching_document(relevant_text, result['source_documents'])
                if matching_doc:
                    parsed_json[flag_type][i]['citation'] = matching_doc
                    parsed_json[flag_type][i]['matched_text'] = matching_doc['matched_text']
                    parsed_json[flag_type][i]['regex_pattern'] = generate_simple_regex(matching_doc['matched_text'])
                else:
                    parsed_json[flag_type][i]['citation'] = None
                    parsed_json[flag_type][i]['matched_text'] = None
                    parsed_json[flag_type][i]['regex_pattern'] = None
        
        analysis_results[component] = {
            "response": parsed_json,
            "source_documents": source_docs
        }
    
    overall_commentary = await asyncio.to_thread(generate_overall_summary, analysis_results)
    analysis_data = {
        "property_id": property_id,
        "status": "completed",
        "analysis_results": json.dumps(analysis_results),
        "overall_commentary": overall_commentary["text"],
        "created_at": now,
        "updated_at": now
    }
    
    supabase.table('property_analysis_v2').upsert(analysis_data).execute()
    print(f"Analysis completed for property {property_id}")