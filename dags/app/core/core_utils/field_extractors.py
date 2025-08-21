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

def extract_amcompany_custom_attribute_value(extension_attributes, field_name):
    """
    Return the value of the attribute with the given field_name
    from 'amcompany_attributes' inside extension_attributes.
    """
    if not extension_attributes:
        return None
    amcompany_attributes = extension_attributes.get("amcompany_attributes")
    if not isinstance(amcompany_attributes, dict):
        return None
    return amcompany_attributes.get(field_name)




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