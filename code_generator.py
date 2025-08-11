import os
import json
import re
import argparse
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.prompts import PromptTemplate

def generate_code_snippets(topic: str, num_sections: int) -> list:
    """
    Uses a Large Language Model to generate a specific number of code snippets
    for a given topic and returns them as a list of dictionaries.
    """
    print(f"INFO: Using LLM to generate {num_sections} snippets for '{topic}'...")

    # Use a powerful model for better adherence to complex JSON formatting
    llm = ChatGroq(model_name="llama3-70b-8192", temperature=0.2)

    template = """
    You are an expert programmer and technical writer. Your task is to generate exactly {num_sections} distinct, important, and commonly used code snippets for the given topic.
    The output MUST be a valid JSON list of dictionaries. Each dictionary represents a self-contained section and MUST have exactly three keys: "subheading", "body", and "code".

    - "subheading": A short, descriptive title for the code snippet.
    - "body": A one-sentence explanation of the code's purpose, written as a comment.
    - "code": The actual code snippet, represented as a JSON list of strings, where each string is one line of code.

    Topic: "{topic}"

    Generate ONLY the JSON output for {num_sections} sections. Do not include any conversational text or markdown formatting before or after the JSON list.
    """
    prompt = PromptTemplate(template=template, input_variables=["topic", "num_sections"])
    chain = prompt | llm
    response = chain.invoke({"topic": topic, "num_sections": num_sections})

    try:
        # Extract the JSON part from the LLM's potentially messy response
        match = re.search(r'\[.*\]', response.content, re.DOTALL)
        if not match:
            raise ValueError("No JSON list found in the LLM response.")
        json_string = match.group(0)
        content_list = json.loads(json_string)

        if not isinstance(content_list, list):
             raise ValueError("LLM did not return a list.")

        # Add a validation step to filter out malformed dictionaries
        validated_content = []
        required_keys = {"subheading", "body", "code"}
        for item in content_list:
            if isinstance(item, dict) and required_keys.issubset(item.keys()):
                # Post-process the 'code' field to handle the list of strings
                if isinstance(item.get("code"), list):
                    item["code"] = "\n".join(item["code"])
                validated_content.append(item)
            else:
                print(f"WARNING: Discarding malformed item from LLM: {item}")

        if len(validated_content) < num_sections:
            print(f"WARNING: LLM returned only {len(validated_content)} valid sections, expected {num_sections}.")

        return validated_content

    except Exception as e:
        print(f"ERROR: Failed to parse LLM response: {e}")
        print(f"LLM Raw Response:\n{response.content}")
        return []

if __name__ == "__main__":
    # Load environment variables
    load_dotenv()
    if not os.getenv("GROQ_API_KEY"):
        raise ValueError("GROQ_API_KEY not found in .env file. Please create a .env file with your key.")

    # --- Command-Line Argument Parsing ---
    parser = argparse.ArgumentParser(description="Generate code snippets using an AI model.")
    parser.add_argument("topic", type=str, help="The topic for which to generate code snippets (e.g., 'Pandas DataFrame Operations').")
    parser.add_argument("-n", "--num_sections", type=int, default=4, help="Number of sections to generate (e.g., 4, 9, 16).")
    parser.add_argument("-o", "--output_file", type=str, default="output/content.json", help="The path to save the generated JSON file.")
    
    args = parser.parse_args()

    # --- Main Execution ---
    print(f"Starting code generation for topic: '{args.topic}'")
    generated_content = generate_code_snippets(args.topic, args.num_sections)
    
    if generated_content:
        # Ensure output directory exists
        output_dir = os.path.dirname(args.output_file)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)
            
        # Save the content to a JSON file
        try:
            with open(args.output_file, 'w', encoding='utf-8') as f:
                json.dump(generated_content, f, indent=4)
            print(f"\n✅ Successfully generated content and saved to '{args.output_file}'")
        except PermissionError:
            print(f"\n❌ ERROR: Permission denied to write to '{args.output_file}'. Please check your folder permissions.")
        except Exception as e:
            print(f"\n❌ ERROR: Failed to write to file. {e}")

    else:
        print("\n❌ Failed to generate content.")
