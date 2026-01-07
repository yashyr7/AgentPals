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

from app.dependencies import get_qdrant_client, get_supabase_client
from ..config import settings
from .common import COLLECTION_NAME, embeddings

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
  "red_flags": [sentence1, ...],
  "yellow_flags": [sentence1, ...],
  "green_flags": [sentence1, ...]
}}

Only include sentences that make sense for the provided context and house component.

**Important Guidelines**:
1. Do not include any general advisory statements such as "further inspections and reviews may be necessary to fully understand the extent of any issues.
2. Do not mention anything about the source of the information.
3. Use your expert knowledge to accurately identify potential issues or areas of concern (RED flags), areas that may need monitoring or further inspection (YELLOW flags), and areas where no issues are found (GREEN flags).
4. Focus solely on identifying flags based on the data provided, without adding general advice or commentary on the quality of the disclosures.
5. Ensure that the analysis is detailed and reflects expert-level understanding of real estate disclosures.

Below are some examples for different components:

1. For **House component** : ROOF:  

Sample Output: 

{{
  "red_flags": [
    "Flashing rust: Portions of the roof flashing are rusting and require immediate attention to prevent further deterioration and potential leaks.",
    "Rear roof deterioration: The rear roof covering material shows signs of aging and deterioration, with missing or damaged shingles. Repairs or replacement are recommended by a licensed roofer."
  ],
  "yellow_flags": [
    "Steep roof access: The roof's surface is too steep for a walk-through inspection, limiting the ability to identify potential issues that may not be visible from the roof edge."
  ],
  "green_flags": [
    "Flashing condition: The roof flashing is overall in serviceable condition, with only minor rusting that can be addressed through local repairs.",
    "Skylight condition: Skylights show no signs of leaking from the interior."
  ]
}}

2. For **House component** : HVAC  

Sample Output: 

{{
  "red_flags": [],
  "yellow_flags": [
    "The heat exchanger, an essential component of the HVAC system, was not inspected due to construction constraints. Without a thorough inspection, there is a potential unknown issue."
  ],
  "green_flags": [
    "The HVAC system is equipped with an electronic ignition, a good energy-saving feature. The blower assembly, filter, cabinet, exhaust flue, ductwork, and thermostat are all in serviceable condition."
  ]
}}

3. For **House component**: Foundation  

Sample Output: 

{{
  "red_flags": [
    "Evidence of moisture penetration in the foundation and support framing, which can lead to significant issues like fungus, pest infestations, and structural damage."
  ],
  "yellow_flags": [
    "Inaccessible areas of the foundation and support framing due to excessive storage and closed walls/ceilings. Limited inspection reveals minor cracks (<1/8 inch) in the foundation, but the full extent of potential issues is unknown."
  ],
  "green_flags": [
    "The exposed portions of the perimeter foundation walls and retaining walls are in overall serviceable condition, with no open cracks or signs of previous movement detected."
  ]
}}

4. For **House component**: Electrical 

Sample Output: 
{{
  "red_flags": [
    "Knob and tube wiring present. This type of wiring is obsolete and considered a safety hazard, often resulting in costly replacements to meet modern electrical standards."
  ],
  "yellow_flags": [
    "Exposed splices and romex wiring. While functional, these should be enclosed within approved electrical junction boxes and conduit for safety and to meet code requirements."
  ],
  "green_flags": [
    "Service entrance, main voltage, service size, distribution panel condition, wiring in the panel, and branch wiring type (Romex) all appear to be in satisfactory condition."
  ]
}}

6. For **House component**: Plumbing

Sample Output:
{{
  "red_flags": [
    "Cast iron and galvanized steel pipes are present in the waste plumbing system. These materials are prone to corrosion and can lead to leaks and water quality issues, requiring costly repairs or replacements."
  ],
  "yellow_flags": [
    "ABS plastic plumbing was observed. While this material is durable and less likely to corrode, it may be more susceptible to physical damage."
  ],
  "green_flags": [
    "No evidence of leakage was observed, and functional drainage was verified. The visible portions of the waste plumbing and water heater appear to be in overall serviceable condition."
  ]
}}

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
  "red_flags": [sentence1, ...],
  "yellow_flags": [sentence1, ...],
  "green_flags": [sentence1, ...]
}}

Only include sentences that make sense for the provided context.

**Important Guidelines**:
1. Focus on identifying termite-specific issues and prevention measures without providing general advice.
2. Ensure that the analysis reflects an expert-level understanding of termite-related risks and preventative actions.
3. Make sure to use the context to explain the flags generated.
4. NOTE: IMPORTANT -> You must find red flags in TERMITE/PEST report document in Section 1, and yellow flags in TERMITE/PEST report document in Section 2. NOTE YOU SHOULD ONLY FOCUS ON THE FINDINGS, NOT THE RECOMMENDATION.

Example output for **House component** : Termite:

{{
  "red_flags": ["Evidence of hollowed or damaged wood, particularly with a honeycomb appearance, could indicate an active termite infestation or past damage that wasn't properly treated."],
  "yellow_flags": [],
  "green_flags": ["The home has a termite prevention system installed, such as soil treatments, bait stations, or regular professional inspections, indicating proactive care."]
}}

Provide datapoints for RED, YELLOW, and GREEN flags in this order based on the following context of the house component:
- **Context**: {context} 
- **House component**: {question}  
"""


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
        component_analysis_str += f"  - RED flags: {', '.join(results['response']['red_flags'])}\n"
        component_analysis_str += f"  - YELLOW flags: {', '.join(results['response']['yellow_flags'])}\n"
        component_analysis_str += f"  - GREEN flags: {', '.join(results['response']['green_flags'])}\n"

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

async def start_analysis_task(property_id: str):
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
        analysis_results[component] = {
            "response": parsed_json,
            "source_documents": source_docs
        }
    
    overall_summary = await asyncio.to_thread(generate_overall_summary, analysis_results)
    
    now = datetime.utcnow().isoformat()
    # Use an asynchronous database operation if available
    supabase.table('property_analysis').update({
        "status": "completed",
        "analysis_results": json.dumps(analysis_results),
        "overall_commentary": overall_summary["text"],
        "updated_at": now
    }).eq("property_id", property_id).execute()
    
    print(f"Analysis completed for property {property_id}")