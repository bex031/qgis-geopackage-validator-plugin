# -*- coding: utf-8 -*-
"""
This script initializes the plugin, making it known to QGIS.
"""


def classFactory(iface):
    """Load Marine Basemap Validator class from file validator.
    
    :param iface: A QGIS interface instance.
    :type iface: QgsInterface
    """
    from .validator import MarineBasemapValidator
    return MarineBasemapValidator(iface)
