import csv
import pandas as pd
import xml.etree.ElementTree as ET
import re
from lxml import etree

def extract_tableau_columns_to_df(input_file):
    """
    Parses a Tableau workbook file (.twb) to extract basic column metadata.
    """
    columns_data = []
    try:
        # Use standard library XML parser for this initial broad extraction
        for event, elem in ET.iterparse(input_file, events=('end',)):
            if elem.tag == 'column':
                columns_data.append({
                    'name': elem.attrib.get('name', ''),
                    'caption': elem.attrib.get('caption', ''),
                    'datatype': elem.attrib.get('datatype', ''),
                    'role': elem.attrib.get('role', ''),
                    'formula': elem.find('calculation').attrib.get('formula', '') if elem.find('calculation') is not None else ''
                })
                elem.clear()  # Free memory
    except ET.ParseError as e:
        print(f"XML parsing for columns stopped at error: {e}")
    
    df = pd.DataFrame(columns_data)
    return df

def extract_tableau_sets(xml_content):
    """
    Parses Tableau XML content to extract information about sets.
    """
    sets_info = []
    xml_content = re.sub(r'\suser:ui-[a-zA-Z-]+="[^"]*"', '', xml_content, flags=re.UNICODE)
    xml_content = xml_content.strip()
    try:
        # Wrap content if it's a fragment
        if not xml_content.startswith('<?xml'):
            xml_to_parse = f"<root>{xml_content}</root>"
        else:
            xml_to_parse = xml_content
            
        root = ET.fromstring(xml_to_parse)
        for group in root.findall('.//group'):
            group_name = group.get('name', '')
            if group_name and group_name.startswith('[Set'):
                dependent_field = 'Not found'
                groupfilter = group.find('.//groupfilter')
                if groupfilter is not None:
                    dependent_field = groupfilter.get('level') or groupfilter.get('member')

                sets_info.append({
                    'name': group_name,
                    'caption': group.get('caption', 'No caption found'),
                    'formula': dependent_field
                })
    except ET.ParseError as e:
        print(f"Error parsing XML for sets: {e}")
        
    return pd.DataFrame(sets_info)

def extract_tableau_groups(input_file):
    """
    Parses a Tableau workbook file (.twb) using lxml to extract group metadata.
    """
    groups_data = []
    try:
        for event, elem in etree.iterparse(input_file, events=('end',)):
            if elem.tag == 'column':
                calc_elem = elem.find('.//calculation[@column]')
                if calc_elem is not None:
                    group_items = []
                    for bin_elem in calc_elem.findall('.//bin'):
                        bin_name = bin_elem.attrib.get('default-name', '')
                        bin_values = [v.text for v in bin_elem.findall('.//value') if v.text]
                        if bin_values:
                            group_items.append(f"{bin_name}: {', '.join(bin_values)}")
                    
                    if group_items:
                        groups_data.append({
                            'name': elem.attrib.get('name', ''),
                            'caption': elem.attrib.get('caption', ''),
                            'formula': calc_elem.attrib.get('column', ''),
                            'definition': ' | '.join(group_items)
                        })
                elem.clear()
    except etree.XMLSyntaxError as e:
        print(f"XML parsing for groups stopped at error: {e}")
        
    df_groups = pd.DataFrame(groups_data).drop_duplicates()
    print(f"Processing complete for groups. Total extracted: {len(df_groups)}")
    return df_groups

def extract_db_parameters_to_df(input_file):
    """
    Parses a Tableau workbook file (.twb) to accurately extract parameter metadata
    by checking for the 'param-domain-type' attribute.
    """
    parameter_metadata = []
    try:
        tree = etree.parse(input_file)
        root = tree.getroot()
        for elem in root.findall('.//column'):
            if elem.get('param-domain-type') is not None:
                formula = ''
                calc_elem = elem.find('calculation')
                if calc_elem is not None:
                    formula = calc_elem.get('formula', '')
                parameter_metadata.append({
                    'name': elem.get('name', ''),
                    'caption': elem.get('caption', ''),
                    'datatype': elem.get('datatype', ''),
                    'role': elem.get('role', ''),
                    'formula': formula
                })
    except etree.XMLSyntaxError as e:
        print(f"XML parsing for parameters stopped at error: {e}")
        
    return pd.DataFrame(parameter_metadata).drop_duplicates().reset_index(drop=True)

def extract_parameters_from_formulas(formulas: list) -> list:
    """
    Extracts unique parameter names referenced within calculation formulas.
    """
    pattern = re.compile(r"\[Parameters\]\.\[([^\]]+)\]")
    unique_parameters = set()
    for formula in formulas:
        if isinstance(formula, str):
            found_params = pattern.findall(formula)
            if found_params:
                unique_parameters.update(found_params)
    return list(unique_parameters)

def make_formula_readable(formula, name_to_caption):
    """
    Replace field names (e.g., [Calculation_123]) in a formula with their user-defined captions.
    """
    if pd.isna(formula) or str(formula).strip() == '':
        return formula
    
    formula_str = str(formula)
    
    def replace_field(match):
        full_field = match.group(0)
        return name_to_caption.get(full_field, full_field) # Use .get for safe lookup

    # This pattern finds any string inside square brackets
    pattern = r'\[[^\]]+\]'
    readable_formula = re.sub(pattern, replace_field, formula_str)
    return readable_formula

def main():
    """
    Main function to orchestrate the extraction and processing of Tableau metadata.
    """
    input_file = "YOUR_TABLEAU_FILE.twb"
    output_file = "tableau_metadata.csv"

    # 1. Initial data extraction
    df = extract_tableau_columns_to_df(input_file)
    df = df.dropna(how='all').drop_duplicates()
    df = df[df['name'] != '']
    df['entity'] = 'calculated fields' # Default entity

    # 2. Extract and merge Sets
    with open(input_file, 'r', encoding='utf-8') as file:
        full_xml_content = file.read()
    sets_df = extract_tableau_sets(full_xml_content)
    sets_df['entity'] = 'sets'
    df2 = pd.concat([df, sets_df], ignore_index=True)

    # 3. Extract and merge Groups
    df_groups = extract_tableau_groups(input_file)
    df_groups['entity'] = 'groups'
    # Get datatype and role for groups from the main df
    group_info = df2[df2['name'].isin(df_groups['name'])]
    datatype_map = dict(zip(group_info['name'], group_info['datatype']))
    role_map = dict(zip(group_info['name'], group_info['role']))
    df_groups['datatype'] = df_groups['name'].map(datatype_map)
    df_groups['role'] = df_groups['name'].map(role_map)
    # Remove original group entries and append corrected ones
    df2 = pd.concat([df2[~df2['name'].isin(df_groups['name'])], df_groups], ignore_index=True)

    # 4. Identify Parameters used in Calculations
    calc_params_list = extract_parameters_from_formulas(list(df2['formula'].dropna()))
    calc_params = ['[' + param + ']' for param in calc_params_list]
    df2.loc[df2['name'].isin(calc_params), 'entity'] = 'parameters'

    # 5. Accurately identify all defined Parameters
    dashboard_params = extract_db_parameters_to_df(input_file)
    dashboard_params['entity'] = 'parameters'
    # Add any newly found parameters
    new_params = dashboard_params[~dashboard_params['name'].isin(df2['name'])]
    if not new_params.empty:
        df2 = pd.concat([df2, new_params], ignore_index=True)
    # Update entity for any existing fields now identified as parameters
    df2.loc[df2['name'].isin(dashboard_params['name']), 'entity'] = 'parameters'

    # 6. Classify Raw Fields
    df2.loc[df2['formula'] == '', 'entity'] = 'raw field'

    # 7. Create Readable Formulas
    name_to_caption = {row['name']: f"[{row['caption']}]" for _, row in df2.iterrows() if pd.notna(row['caption']) and row['caption']}
    result_df = df2.copy()
    result_df['formula_readable'] = result_df['formula'].apply(lambda f: make_formula_readable(f, name_to_caption))

    # 8. Save to CSV
    result_df.to_csv(output_file, index=False, quoting=csv.QUOTE_ALL)
    print(f"Processing complete. Output saved to '{output_file}'")
    print("\nEntity Counts:")
    print(result_df['entity'].value_counts())


if __name__ == '__main__':
    # The 'lxml' library is required. Install it if you haven't:
    # pip install lxml
    main()
