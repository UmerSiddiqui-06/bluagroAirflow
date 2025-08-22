# custom_attribute_utils.py
import json
def extract_custom_attribute_value(custom_attributes, field_name):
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

def extract_amcompany_custom_attribute_value_from_customer(customer, field_name):
    """
    Return the value of the attribute with the given field_name
    from 'amcompany_attributes' inside extension_attributes.
    """
    extension_attributes = customer["extension_attributes"]
    if not extension_attributes:
        return None
    amcompany_attributes = extension_attributes.get("amcompany_attributes")
    if not isinstance(amcompany_attributes, dict):
        return None
    return amcompany_attributes.get(field_name)

def extract_amcompany_custom_attribute_value_from_company(company, field_name):
    """
    Extract a value from 'amcompany_custom_attributes' inside extension_attributes.
    The 'amcompany_custom_attributes' field is stored as a JSON string.
    """
    if not company or not isinstance(company, dict):
        return None
    
    extension_attributes = company.get("extension_attributes")
    if not extension_attributes or not isinstance(extension_attributes, dict):
        return None
    
    raw_attrs = extension_attributes.get("amcompany_custom_attributes")
    if not raw_attrs:
        return None
    
    try:
        custom_attrs = json.loads(raw_attrs)
    except (ValueError, TypeError):
        return None
    
    return custom_attrs.get(field_name)



def extract_default_billing_address(addresses):
    for address in addresses:
        if address.get("default_billing", False):
            return address
    return None  # No default billing address found

def extract_default_shipping_address(addresses):
    for address in addresses:
        if address.get("default_shipping", False):
            return address
    return None  # No default shipping address found