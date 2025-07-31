# custom_attribute_utils.py

from typing import List, Dict, Optional

def extract_custom_attribute_value(custom_attributes: List[Dict], field_name: str) -> Optional[str]:
    """
    Return the value of the attribute with the given field_name (attribute_code)
    from a list of custom_attributes.

    Args:
        custom_attributes: List of dictionaries, each containing 'attribute_code' and 'value'.
        field_name: The name of the field to find.

    Returns:
        The value if found, otherwise None.
    """
    if not custom_attributes:
        return None
    for attr in custom_attributes:
        if attr.get("attribute_code") == field_name:
            return attr.get("value")
    return None
