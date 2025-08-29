# encoding: utf-8
"""
CONTROL AVANZADO DE VISIBILIDAD DE VÍNCULOS
Script con gestión completa para vistas y plantillas de vista
Permite controlar la visibilidad de vínculos tanto en vistas normales como en plantillas
"""

import datetime
import json
import os
from System import Environment
from pyrevit import revit, DB, forms, script
from System.Collections.Generic import List
import clr
clr.AddReference('System.Windows.Forms')
clr.AddReference('System.Drawing')

from System.Windows.Forms import (
    Form, Button, Label, ListBox, CheckedListBox, ComboBox, TextBox, Panel,
    SelectionMode, DialogResult, MessageBox, MessageBoxButtons,
    MessageBoxIcon, FormBorderStyle, FormStartPosition,
    ComboBoxStyle, CheckBox, RadioButton, GroupBox, Keys,
    ToolTip, PictureBox, FlatStyle, TabControl, TabPage,
    RichTextBox, TreeView, TreeNode, BorderStyle
)
from System.Drawing import Size, Point, Font, FontStyle, Color, ContentAlignment

# =============================================================================
# FUNCIONES CORE REUTILIZABLES
# =============================================================================

def get_project_config_path():
    """Obtener ruta única para configuración del proyecto actual"""
    doc = revit.doc
    
    # Crear carpeta de configuraciones si no existe
    config_folder = os.path.join(
        Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),
        "pyRevit",
        "LinkConfigs"
    )
    if not os.path.exists(config_folder):
        os.makedirs(config_folder)
    
    # Usar GUID del proyecto + nombre como identificador único
    project_guid = doc.ProjectInformation.UniqueId
    project_name = doc.Title.replace(".rvt", "").replace(" ", "_")
    
    # Archivo JSON único para este proyecto
    config_file = "LinkConfig_{0}_{1}.json".format(project_name, project_guid[:8])
    return os.path.join(config_folder, config_file)

def save_custom_config(config_data, link_type_names, is_template_mode=False):
    """Guardar configuración con mapeo a nombres de vínculos"""
    try:
        config_path = get_project_config_path()
        
        # Cargar configuración existente o crear nueva
        if os.path.exists(config_path):
            with open(config_path, 'r') as f:
                save_data = json.load(f)
        else:
            save_data = {
                "project_id": revit.doc.ProjectInformation.UniqueId,
                "project_name": revit.doc.Title,
                "link_configs": {},
                "template_link_configs": {}
            }
        
        # Actualizar timestamp
        save_data["timestamp"] = datetime.datetime.now().isoformat()
        
        # Asegurar que existen ambas secciones
        if "link_configs" not in save_data:
            save_data["link_configs"] = {}
        if "template_link_configs" not in save_data:
            save_data["template_link_configs"] = {}
        
        # Guardar en la sección correcta según el modo
        if is_template_mode:
            # Guardar en configuraciones de plantillas
            for link_name in link_type_names:
                save_data["template_link_configs"][link_name] = config_data
        else:
            # Guardar en configuraciones de vistas
            for link_name in link_type_names:
                save_data["link_configs"][link_name] = config_data
        
        with open(config_path, 'w') as f:
            json.dump(save_data, f, indent=2)
        
        return True
        
    except Exception as ex:
        print("Error guardando config: " + str(ex))
        return False
        
def load_custom_config():
    """Cargar última configuración guardada"""
    try:
        config_path = get_project_config_path()
        if os.path.exists(config_path):
            with open(config_path, 'r') as f:
                data = json.load(f)
                return data
        return None
    except:
        return None

def get_link_custom_settings(view, link_instance):
    """
    Obtener configuración Custom detallada de un vínculo en una vista
    Compatible con Revit 2025+ API
    """
    doc = revit.doc
    custom_config = {}
    
    try:
        link_type_id = link_instance.GetTypeId()
        settings = view.GetLinkOverrides(link_type_id)
        
        # Verificar si está en modo Custom
        if settings.LinkVisibilityType == DB.LinkVisibility.Custom:
            custom_config["mode"] = "Custom"
            
            # Vista vinculada
            if settings.LinkedViewId != DB.ElementId.InvalidElementId:
                linked_doc = link_instance.GetLinkDocument()
                if linked_doc:
                    linked_view = linked_doc.GetElement(settings.LinkedViewId)
                    if linked_view:
                        custom_config["linked_view"] = linked_view.Name
            
            # Filtros de vista - CORREGIDO API 2025.3
            try:
                filter_type = settings.ViewFilterType
                if filter_type == DB.LinkVisibility.ByHostView:
                    custom_config["view_filters"] = "Por vista anfitrión"
                elif filter_type == DB.LinkVisibility.ByLinkView:
                    custom_config["view_filters"] = "Por vista vinculada"
                elif filter_type == DB.LinkVisibility.Custom:
                    custom_config["view_filters"] = "Ninguno"
                else:
                    custom_config["view_filters"] = "Por vista anfitrión"
            except:
                custom_config["view_filters"] = "Por vista anfitrión"
            
            # Rango de vista - CORREGIDO API 2025.3
            try:
                range_type = settings.ViewRange
                if range_type == DB.LinkVisibility.ByHostView:
                    custom_config["view_range"] = "Por vista anfitrión"
                elif range_type == DB.LinkVisibility.ByLinkView:
                    custom_config["view_range"] = "Por vista vinculada"
                else:
                    custom_config["view_range"] = "Por vista anfitrión"
            except:
                custom_config["view_range"] = "Por vista anfitrión"
            
            # Fase - CORREGIDO usando API 2025.3
            try:
                phase_type = settings.GetPhaseType()
                if phase_type == DB.LinkVisibility.ByHostView:
                    custom_config["phase"] = "Por vista anfitrión"
                elif phase_type == DB.LinkVisibility.ByLinkView:
                    custom_config["phase"] = "Por vista vinculada"
                elif phase_type == DB.LinkVisibility.Custom:
                    phase_id = settings.GetPhaseId()
                    if phase_id != DB.ElementId.InvalidElementId:
                        linked_doc = link_instance.GetLinkDocument()
                        if linked_doc:
                            phase = linked_doc.GetElement(phase_id)
                            if phase:
                                custom_config["phase"] = phase.Name
                            else:
                                custom_config["phase"] = "Fase custom (error)"
                    else:
                        custom_config["phase"] = "Fase custom (sin ID)"
                else:
                    custom_config["phase"] = "Por vista anfitrión"
            except Exception as ex:
                custom_config["phase"] = "Error: " + str(ex)
            
            # Filtro de fase
            if hasattr(settings, 'GetPhaseFilterType'):
                filter_type = settings.GetPhaseFilterType()
                if filter_type == DB.LinkVisibility.ByHostView:
                    custom_config["phase_filter"] = "Por vista anfitrión"
                elif filter_type == DB.LinkVisibility.ByLinkView:
                    custom_config["phase_filter"] = "Por vista vinculada"
                elif filter_type == DB.LinkVisibility.Custom:
                    filter_id = settings.GetPhaseFilterId()
                    if filter_id != DB.ElementId.InvalidElementId:
                        linked_doc = link_instance.GetLinkDocument()
                        if linked_doc:
                            phase_filter = linked_doc.GetElement(filter_id)
                            if phase_filter:
                                custom_config["phase_filter"] = phase_filter.Name
                    else:
                        custom_config["phase_filter"] = "Ninguno"
            
            # Nivel de detalle
            if hasattr(settings, 'GetViewDetailLevelType'):
                detail_type = settings.GetViewDetailLevelType()
                if detail_type == DB.LinkVisibility.ByHostView:
                    custom_config["detail_level"] = "Por vista anfitrión"
                elif detail_type == DB.LinkVisibility.ByLinkView:
                    custom_config["detail_level"] = "Por vista vinculada"
                elif detail_type == DB.LinkVisibility.Custom:
                    detail = settings.GetViewDetailLevel()
                    if detail == DB.ViewDetailLevel.Coarse:
                        custom_config["detail_level"] = "Bajo"
                    elif detail == DB.ViewDetailLevel.Medium:
                        custom_config["detail_level"] = "Medio"
                    elif detail == DB.ViewDetailLevel.Fine:
                        custom_config["detail_level"] = "Fino"
            
            # Disciplina
            if hasattr(settings, 'GetDisciplineType'):
                disc_type = settings.GetDisciplineType()
                if disc_type == DB.LinkVisibility.ByHostView:
                    custom_config["discipline"] = "Por vista anfitrión"
                elif disc_type == DB.LinkVisibility.ByLinkView:
                    custom_config["discipline"] = "Por vista vinculada"
                elif disc_type == DB.LinkVisibility.Custom:
                    discipline = settings.GetDiscipline()
                    custom_config["discipline"] = str(discipline).replace("ViewDiscipline.", "")
            
            # Propiedades adicionales - SOLO SI NO SON EL VALOR POR DEFECTO
            if hasattr(settings, 'ColorFill'):
                if settings.ColorFill == DB.LinkVisibility.ByLinkView:
                    custom_config["color_fill"] = "Por vista vinculada"
                # Si es ByHostView (default), no mostrar

            if hasattr(settings, 'ObjectStyles'):
                if settings.ObjectStyles == DB.LinkVisibility.ByLinkView:
                    custom_config["object_styles"] = "Por modelo vinculado"
                # Si es ByHostView (default), no mostrar

            if hasattr(settings, 'NestedLinks'):
                if settings.NestedLinks == DB.LinkVisibility.ByLinkView:
                    custom_config["nested_links"] = "Por vista vinculada"
                # Si es ByHostView (default), no mostrar
        
        elif settings.LinkVisibilityType == DB.LinkVisibility.ByLinkView:
            custom_config["mode"] = "Por vista vinculada"
        else:
            custom_config["mode"] = "Por vista anfitrión"
            
    except Exception as ex:
        custom_config["error"] = str(ex)
    
    return custom_config

def control_link_visibility(view, link, action="toggle"):
    """
    Función simplificada para controlar visibilidad de instancias
    action: "hide", "show", "toggle"
    """
    doc = revit.doc
    result = {"status": None, "error": None}
    
    try:
        # Control directo de la instancia (emplazamiento)
        element_ids = List[DB.ElementId]()
        element_ids.Add(link.Id)
        
        if action == "toggle":
            is_hidden = link.IsHidden(view)
            if is_hidden:
                view.UnhideElements(element_ids)
                result["status"] = "shown"
            else:
                view.HideElements(element_ids)
                result["status"] = "hidden"
        elif action == "hide":
            view.HideElements(element_ids)
            result["status"] = "hidden"
        else:  # show
            view.UnhideElements(element_ids)
            result["status"] = "shown"
    
    except Exception as ex:
        result["error"] = str(ex)

    return result

def control_link_type_visibility(view, link_type, action="toggle"):
    """
    Función específica para controlar visibilidad de tipos de vínculos
    Usada principalmente con plantillas de vista
    """
    doc = revit.doc
    results = {"status": None}
    
    try:
        element_ids = List[DB.ElementId]()
        element_ids.Add(link_type.Id)
        
        # Asegurar que la categoría de vínculos esté visible
        categoria_vinculo = DB.Category.GetCategory(doc, DB.BuiltInCategory.OST_RvtLinks)
        if view.GetCategoryHidden(categoria_vinculo.Id):
            view.SetCategoryHidden(categoria_vinculo.Id, False)
        
        if action == "toggle":
            is_hidden = link_type.IsHidden(view)
            if is_hidden:
                view.UnhideElements(element_ids)
                results["status"] = "shown"
            else:
                view.HideElements(element_ids)
                results["status"] = "hidden"
        elif action == "hide":
            view.HideElements(element_ids)
            results["status"] = "hidden"
        else:  # show
            view.UnhideElements(element_ids)
            results["status"] = "shown"
    
    except Exception as ex:
        return {"error": str(ex)}
    
    return results

def get_link_visibility_status(view, link):
    """
    Obtener estado completo de visibilidad
    Retorna: diccionario con estados
    """
    doc = revit.doc
    status = {
        "main_hidden": False,
        "emplazamiento_hidden": False,
        "category_hidden": False,
        "overall_status": "visible"  # visible, partial, hidden
    }
    
    try:
        # Estado de categoría
        link_category = doc.Settings.Categories.get_Item(DB.BuiltInCategory.OST_RvtLinks)
        status["category_hidden"] = view.GetCategoryHidden(link_category.Id)
        
        # Estado del tipo (principal)
        if hasattr(link, 'GetTypeId'):
            link_type = doc.GetElement(link.GetTypeId())
        else:
            link_type = link  # Es un tipo directamente
        
        if link_type:
            status["main_hidden"] = link_type.IsHidden(view)
        
        # Estado del emplazamiento (solo para instancias)
        if hasattr(link, 'IsHidden'):
            status["emplazamiento_hidden"] = link.IsHidden(view)
        
        # Determinar estado general
        if status["category_hidden"] or status["main_hidden"]:
            status["overall_status"] = "hidden"
        elif status["emplazamiento_hidden"]:
            status["overall_status"] = "partial"
        else:
            status["overall_status"] = "visible"
    
    except:
        pass
    
    return status

def filter_links_by_name(links, pattern, exclude=False):
    """
    Filtrar vínculos por patrón de nombre
    exclude=True invierte el filtro
    """
    doc = revit.doc
    filtered = []
    
    for link in links:
        try:
            # Manejo diferente para instancias y tipos
            if hasattr(link, 'GetLinkDocument'):
                # Es una instancia
                linked_doc = link.GetLinkDocument()
                if linked_doc:
                    name = linked_doc.Title
                else:
                    link_type = doc.GetElement(link.GetTypeId())
                    name = link_type.Name if link_type else ""
            else:
                # Es un tipo
                name = DB.Element.Name.GetValue(link) if hasattr(DB.Element, 'Name') else link.Name
            
            matches = pattern.lower() in name.lower()
            if (matches and not exclude) or (not matches and exclude):
                filtered.append(link)
        except:
            pass
    
    return filtered

def get_link_instance_info(link_instance):
    doc = revit.doc
    info = {
        "file_name": "",
        "placement_name": "",
        "type_name": "",
        "workset_name": "",
        "instance_id": link_instance.Id
    }
    
    try:
        linked_doc = link_instance.GetLinkDocument()
        if linked_doc:
            info["file_name"] = linked_doc.Title
        else:
            link_type = doc.GetElement(link_instance.GetTypeId())
            if link_type:
                info["type_name"] = DB.Element.Name.GetValue(link_type) if hasattr(DB.Element, 'Name') else link_type.Name
                info["file_name"] = info["type_name"]
        
        # Obtener SOLO el sufijo del emplazamiento
        try:
            full_name = link_instance.Name
            if full_name and full_name != "<No compartido>":
                # Si el nombre contiene ":" o "-", tomar solo lo que está después
                if " : " in full_name:
                    placement_part = full_name.split(" : ", 1)[-1]
                elif " - " in full_name:
                    placement_part = full_name.split(" - ", 1)[-1]
                else:
                    placement_part = full_name
                
                # Limpiar variaciones en español e inglés
                terms_to_remove = [
                    "ubicación ", "ubicacion ", "Ubicación ", "Ubicacion ", "UBICACIÓN ", "UBICACION ",
                    "location ", "Location ", "LOCATION ",
                    "emplazamiento ", "Emplazamiento ", "EMPLAZAMIENTO ",
                    "placement ", "Placement ", "PLACEMENT "
                ]
                
                for term in terms_to_remove:
                    placement_part = placement_part.replace(term, "")
                
                info["placement_name"] = placement_part.strip()
        except:
            pass
        
        if not info["placement_name"]:
            instance_name_param = link_instance.get_Parameter(DB.BuiltInParameter.ELEM_NAME_PARAM)
            if instance_name_param:
                param_value = instance_name_param.AsString()
                if param_value and param_value != "<No compartido>":
                    if " : " in param_value:
                        placement_part = param_value.split(" : ", 1)[-1]
                    elif " - " in param_value:
                        placement_part = param_value.split(" - ", 1)[-1]
                    else:
                        placement_part = param_value
                    
                    # Limpiar variaciones en español e inglés
                    terms_to_remove = [
                        "ubicación ", "ubicacion ", "Ubicación ", "Ubicacion ", "UBICACIÓN ", "UBICACION ",
                        "location ", "Location ", "LOCATION ",
                        "emplazamiento ", "Emplazamiento ", "EMPLAZAMIENTO ",
                        "placement ", "Placement ", "PLACEMENT "
                    ]
                    
                    for term in terms_to_remove:
                        placement_part = placement_part.replace(term, "")
                    
                    info["placement_name"] = placement_part.strip()
        
        if doc.IsWorkshared:
            workset_param = link_instance.get_Parameter(DB.BuiltInParameter.ELEM_PARTITION_PARAM)
            if workset_param:
                workset_id = workset_param.AsElementId()
                workset_table = doc.GetWorksetTable()
                workset = workset_table.GetWorkset(workset_id)
                if workset:
                    info["workset_name"] = workset.Name
    
    except Exception as ex:
        pass
    
    return info

def group_links_by_file(link_instances):
    """
    Agrupar instancias de vínculos por archivo
    Retorna diccionario: {nombre_archivo: [lista de instancias]}
    """
    grouped = {}
    doc = revit.doc
    
    for link in link_instances:
        try:
            info = get_link_instance_info(link)
            file_name = info["file_name"] or "Vínculo sin nombre"
            
            if file_name not in grouped:
                grouped[file_name] = []
            grouped[file_name].append({
                "instance": link,
                "info": info
            })
        except:
            pass
    
    return grouped

def reset_links_to_host_view(view, link_instances):
    """Restablecer a Por vista de anfitrión - VERSIÓN CORREGIDA"""
    from Autodesk.Revit.DB import LinkVisibility
    
    doc = revit.doc
    results = {"successful": 0, "failed": 0}
    processed_types = set()
    
    for link_instance in link_instances:
        try:
            link_type_id = link_instance.GetTypeId()
            if link_type_id not in processed_types:
                processed_types.add(link_type_id)
                
                settings = view.GetLinkOverrides(link_type_id)
                
                # SOLO establecer el tipo principal a ByHostView
                # Esto es equivalente a seleccionar el botón amarillo
                settings.LinkVisibilityType = LinkVisibility.ByHostView
                
                # Aplicar - esto restablece TODO automáticamente
                view.SetLinkOverrides(link_type_id, settings)
                results["successful"] += 1
                
        except Exception as ex:
            results["failed"] += 1
    
    return results

# =============================================================================
# CLASE PARA CONFIGURACIÓN CUSTOM (REVIT 2025+) - VERSIÓN CORREGIDA
# =============================================================================

class CustomConfigForm(Form):
    def __init__(self, doc, selected_views, selected_links, link_groups, is_template_mode=False):
        self.doc = doc
        self.selected_views = selected_views
        self.selected_links = selected_links
        self.link_groups = link_groups
        
        # ESTABLECER EL MODO ANTES DE TODO
        self.is_template_mode = is_template_mode
        self.processed_link_types = []
        
        # Cargar datos disponibles
        self.available_views = []
        self.available_phases = []
        self.available_phase_filters = []
        self.linked_document = None
        self.load_available_data()
        
        # Cargar configuración (será procesada correctamente en setup_form)
        self.saved_config = load_custom_config()
        
        # Ahora sí, configurar el formulario
        self.setup_form()
    
    def load_available_data(self):
        """Cargar vistas, fases y filtros disponibles del primer vínculo"""
        if self.selected_links and len(self.selected_links) > 0:
            try:
                first_link = self.selected_links[0]
                self.linked_document = first_link.GetLinkDocument()
                if self.linked_document:
                    # Cargar vistas
                    for v in DB.FilteredElementCollector(self.linked_document).OfClass(DB.View):
                        if not v.IsTemplate and v.ViewType == DB.ViewType.FloorPlan:
                            self.available_views.append(v)
                    self.available_views.sort(key=lambda x: x.Name)
                    
                    # Cargar fases del documento vinculado
                    phases_collector = DB.FilteredElementCollector(self.linked_document).OfClass(DB.Phase)
                    for phase in phases_collector:
                        self.available_phases.append(phase)
                    self.available_phases.sort(key=lambda x: x.Name)
                    
                    # Cargar filtros de fase del documento vinculado
                    phase_filters = DB.FilteredElementCollector(self.linked_document).OfClass(DB.PhaseFilter)
                    for pf in phase_filters:
                        self.available_phase_filters.append(pf)
                    self.available_phase_filters.sort(key=lambda x: x.Name)
            except:
                pass
    
    def setup_form(self):
    # PRIMERO: Establecer el título según el modo
        if hasattr(self, 'is_template_mode') and self.is_template_mode:
            self.Text = "Configuración de visualización para Plantillas de Vista"
        else:
            self.Text = "Configuración de visualización de Vínculos RVT"
        
        self.Size = Size(680, 690)
        self.StartPosition = FormStartPosition.CenterScreen
        
        # Panel principal
        main_panel = Panel()
        main_panel.Location = Point(20, 20)
        main_panel.Size = Size(615, 540)
        main_panel.BorderStyle = BorderStyle.FixedSingle
        main_panel.BackColor = Color.FromArgb(250, 250, 250)
        self.Controls.Add(main_panel)
        
        # Título
        title_label = Label()
        if hasattr(self, 'is_template_mode') and self.is_template_mode:
            title_label.Text = "Aplicar a {0} plantilla(s) seleccionada(s)".format(len(self.selected_views))
        else:
            title_label.Text = "Aplicar a {0} vínculo(s) seleccionado(s)".format(len(self.selected_links))
        title_label.Font = Font("Arial", 9, FontStyle.Bold)
        title_label.Location = Point(10, 10)
        title_label.Size = Size(380, 20)
        main_panel.Controls.Add(title_label)
        
        # AHORA SÍ: Preparar configuración guardada DESPUÉS de saber el modo
        saved_config_to_apply = None
        if self.saved_config:
            # CLAVE: Elegir la sección correcta según el modo YA ESTABLECIDO
            if hasattr(self, 'is_template_mode') and self.is_template_mode:
                link_configs = self.saved_config.get("template_link_configs", {})
            else:
                link_configs = self.saved_config.get("link_configs", {})
            
            # Buscar si algún vínculo seleccionado tiene config guardada
            if link_configs:  # Verificar que no esté vacío
                for link in self.selected_links:
                    try:
                        link_type = self.doc.GetElement(link.GetTypeId())
                        link_name = DB.Element.Name.GetValue(link_type) if hasattr(DB.Element, 'Name') else link_type.Name
                        if link_name in link_configs:
                            saved_config_to_apply = link_configs[link_name]
                            break
                    except:
                        pass
        
        y_pos = 60
        
        # Vista vinculada
        lbl1 = Label()
        
        # Vista vinculada
        lbl1 = Label()
        lbl1.Text = "Vista vinculada:"
        lbl1.Location = Point(15, y_pos)
        lbl1.Size = Size(150, 20)
        main_panel.Controls.Add(lbl1)
        
        self.view_combo = ComboBox()
        self.view_combo.Location = Point(200, y_pos - 2)
        self.view_combo.Size = Size(400, 25)
        self.view_combo.DropDownStyle = ComboBoxStyle.DropDownList
        self.view_combo.Items.Add("<None>")
        for v in self.available_views:
            self.view_combo.Items.Add("Floor Plan: " + v.Name)
        self.view_combo.SelectedIndex = saved_config_to_apply.get("linked_view_index", 0) if saved_config_to_apply else 0
        main_panel.Controls.Add(self.view_combo)
        y_pos += 45
       
        # Filtros de vista
        lbl2 = Label()
        lbl2.Text = "Filtro de vista:"
        lbl2.Location = Point(15, y_pos)
        lbl2.Size = Size(150, 20)
        main_panel.Controls.Add(lbl2)
        
        self.filter_combo = ComboBox()
        self.filter_combo.Location = Point(200, y_pos - 2)
        self.filter_combo.Size = Size(400, 25)
        self.filter_combo.DropDownStyle = ComboBoxStyle.DropDownList
        self.filter_combo.Items.Add("<By host view>")
        self.filter_combo.Items.Add("<By linked view>")
        self.filter_combo.Items.Add("None")
        # Aplicar valor guardado si existe
        if saved_config_to_apply and "filter" in saved_config_to_apply:
            for i in range(self.filter_combo.Items.Count):
                if self.filter_combo.Items[i] == saved_config_to_apply["filter"]:
                    self.filter_combo.SelectedIndex = i
                    break
        else:
            self.filter_combo.SelectedIndex = 0
        main_panel.Controls.Add(self.filter_combo)
        y_pos += 45
         
        # Rango de vista
        lbl3 = Label()
        lbl3.Text = "Rango de vista:"
        lbl3.Location = Point(15, y_pos)
        lbl3.Size = Size(150, 25)
        main_panel.Controls.Add(lbl3)
        
        self.range_combo = ComboBox()
        self.range_combo.Location = Point(200, y_pos - 2)
        self.range_combo.Size = Size(400, 25)
        self.range_combo.DropDownStyle = ComboBoxStyle.DropDownList
        self.range_combo.Items.Add("<By host view>")
        self.range_combo.Items.Add("<By linked view>")
        # Aplicar valor guardado
        if saved_config_to_apply and "range" in saved_config_to_apply:
            for i in range(self.range_combo.Items.Count):
                if self.range_combo.Items[i] == saved_config_to_apply["range"]:
                    self.range_combo.SelectedIndex = i
                    break
        else:
            self.range_combo.SelectedIndex = 0
        main_panel.Controls.Add(self.range_combo)
        y_pos += 45
        
        # Fase
        lbl4 = Label()
        lbl4.Text = "Fase:"
        lbl4.Location = Point(15, y_pos)
        lbl4.Size = Size(100, 20)
        main_panel.Controls.Add(lbl4)
        
        self.phase_combo = ComboBox()
        self.phase_combo.Location = Point(200, y_pos - 2)
        self.phase_combo.Size = Size(400, 25)
        self.phase_combo.DropDownStyle = ComboBoxStyle.DropDownList
        self.phase_combo.Items.Add("<By host view>")
        self.phase_combo.Items.Add("<By linked view>")
        for phase in self.available_phases:
            self.phase_combo.Items.Add(phase.Name)
        # Aplicar valor guardado
        if saved_config_to_apply and "phase" in saved_config_to_apply:
            for i in range(self.phase_combo.Items.Count):
                if self.phase_combo.Items[i] == saved_config_to_apply["phase"]:
                    self.phase_combo.SelectedIndex = i
                    break
        else:
            self.phase_combo.SelectedIndex = 0
        main_panel.Controls.Add(self.phase_combo)
        y_pos += 45
        
        # Filtro de fase
        lbl5 = Label()
        lbl5.Text = "Filtro de fase:"
        lbl5.Location = Point(15, y_pos)
        lbl5.Size = Size(150, 20)
        main_panel.Controls.Add(lbl5)
        
        self.phase_filter_combo = ComboBox()
        self.phase_filter_combo.Location = Point(200, y_pos - 2)
        self.phase_filter_combo.Size = Size(400, 25)
        self.phase_filter_combo.DropDownStyle = ComboBoxStyle.DropDownList
        self.phase_filter_combo.Items.Add("<By host view>")
        self.phase_filter_combo.Items.Add("<By linked view>")
        self.phase_filter_combo.Items.Add("None")
        for pf in self.available_phase_filters:
            self.phase_filter_combo.Items.Add(pf.Name)
        # Aplicar valor guardado
        if saved_config_to_apply and "phase_filter" in saved_config_to_apply:
            for i in range(self.phase_filter_combo.Items.Count):
                if self.phase_filter_combo.Items[i] == saved_config_to_apply["phase_filter"]:
                    self.phase_filter_combo.SelectedIndex = i
                    break
        else:
            self.phase_filter_combo.SelectedIndex = 0
        main_panel.Controls.Add(self.phase_filter_combo)
        y_pos += 45
        
        # Nivel de detalle
        lbl6 = Label()
        lbl6.Text = "Nivel de detalle:"
        lbl6.Location = Point(15, y_pos)
        lbl6.Size = Size(180, 20)
        main_panel.Controls.Add(lbl6)
        
        self.detail_combo = ComboBox()
        self.detail_combo.Location = Point(200, y_pos - 2)
        self.detail_combo.Size = Size(400, 25)
        self.detail_combo.DropDownStyle = ComboBoxStyle.DropDownList
        self.detail_combo.Items.Add("<By host view>")
        self.detail_combo.Items.Add("<By linked view>")
        self.detail_combo.Items.Add("Coarse")
        self.detail_combo.Items.Add("Medium")
        self.detail_combo.Items.Add("Fine")
        # Aplicar valor guardado
        if saved_config_to_apply and "detail" in saved_config_to_apply:
            for i in range(self.detail_combo.Items.Count):
                if self.detail_combo.Items[i] == saved_config_to_apply["detail"]:
                    self.detail_combo.SelectedIndex = i
                    break
        else:
            self.detail_combo.SelectedIndex = 0
        main_panel.Controls.Add(self.detail_combo)
        y_pos += 45
        
        # Disciplina
        lbl7 = Label()
        lbl7.Text = "Disciplina:"
        lbl7.Location = Point(15, y_pos)
        lbl7.Size = Size(150, 25)
        main_panel.Controls.Add(lbl7)
        
        self.discipline_combo = ComboBox()
        self.discipline_combo.Location = Point(200, y_pos - 2)
        self.discipline_combo.Size = Size(400, 25)
        self.discipline_combo.DropDownStyle = ComboBoxStyle.DropDownList
        self.discipline_combo.Items.Add("<By host view>")
        self.discipline_combo.Items.Add("<By linked view>")
        self.discipline_combo.Items.Add("Architectural")
        self.discipline_combo.Items.Add("Structural")
        self.discipline_combo.Items.Add("Mechanical")
        self.discipline_combo.Items.Add("Electrical")
        self.discipline_combo.Items.Add("Coordination")
        # Aplicar valor guardado
        if saved_config_to_apply and "discipline" in saved_config_to_apply:
            for i in range(self.discipline_combo.Items.Count):
                if self.discipline_combo.Items[i] == saved_config_to_apply["discipline"]:
                    self.discipline_combo.SelectedIndex = i
                    break
        else:
            self.discipline_combo.SelectedIndex = 0
        main_panel.Controls.Add(self.discipline_combo)
        y_pos += 45
        
        # Relleno de color
        lbl8 = Label()
        lbl8.Text = "Relleno de color:"
        lbl8.Location = Point(15, y_pos)
        lbl8.Size = Size(150, 20)
        main_panel.Controls.Add(lbl8)
        
        self.color_combo = ComboBox()
        self.color_combo.Location = Point(200, y_pos - 2)
        self.color_combo.Size = Size(400, 25)
        self.color_combo.DropDownStyle = ComboBoxStyle.DropDownList
        self.color_combo.Items.Add("<By host view>")
        self.color_combo.Items.Add("<By linked view>")
        # Aplicar valor guardado
        if saved_config_to_apply and "color" in saved_config_to_apply:
            for i in range(self.color_combo.Items.Count):
                if self.color_combo.Items[i] == saved_config_to_apply["color"]:
                    self.color_combo.SelectedIndex = i
                    break
        else:
            self.color_combo.SelectedIndex = 0
        main_panel.Controls.Add(self.color_combo)
        y_pos += 45
        
        # Estilos de objetos
        lbl9 = Label()
        lbl9.Text = "Estilos de objetos:"
        lbl9.Location = Point(15, y_pos)
        lbl9.Size = Size(180, 20)
        main_panel.Controls.Add(lbl9)
        
        self.object_combo = ComboBox()
        self.object_combo.Location = Point(200, y_pos - 2)
        self.object_combo.Size = Size(400, 25)
        self.object_combo.DropDownStyle = ComboBoxStyle.DropDownList
        self.object_combo.Items.Add("<By host model>")
        self.object_combo.Items.Add("<By linked model>")
        # Aplicar valor guardado
        if saved_config_to_apply and "object" in saved_config_to_apply:
            for i in range(self.object_combo.Items.Count):
                if self.object_combo.Items[i] == saved_config_to_apply["object"]:
                    self.object_combo.SelectedIndex = i
                    break
        else:
            self.object_combo.SelectedIndex = 0
        main_panel.Controls.Add(self.object_combo)
        y_pos += 45
        
        # Vínculos anidados
        lbl10 = Label()
        lbl10.Text = "Vinculos anidados:"
        lbl10.Location = Point(15, y_pos)
        lbl10.Size = Size(180, 20)
        main_panel.Controls.Add(lbl10)
        
        self.nested_combo = ComboBox()
        self.nested_combo.Location = Point(200, y_pos - 2)
        self.nested_combo.Size = Size(400, 25)
        self.nested_combo.DropDownStyle = ComboBoxStyle.DropDownList
        self.nested_combo.Items.Add("<By parent link>")
        self.nested_combo.Items.Add("<By linked view>")
        # Aplicar valor guardado
        if saved_config_to_apply and "nested" in saved_config_to_apply:
            for i in range(self.nested_combo.Items.Count):
                if self.nested_combo.Items[i] == saved_config_to_apply["nested"]:
                    self.nested_combo.SelectedIndex = i
                    break
        else:
            self.nested_combo.SelectedIndex = 0
        main_panel.Controls.Add(self.nested_combo)
        
        # Botones
        ok_btn = Button()
        ok_btn.Text = "OK"
        ok_btn.Location = Point(460, 580)
        ok_btn.Size = Size(80, 28)
        ok_btn.Click += self.apply_configs
        self.Controls.Add(ok_btn)
        
        cancel_btn = Button()
        cancel_btn.Text = "Cancel"
        cancel_btn.Location = Point(550, 580)
        cancel_btn.Size = Size(80, 28)
        cancel_btn.Click += lambda s,e: self.Close()
        self.Controls.Add(cancel_btn)
    
    def apply_configs(self, sender, e):
        """Aplicar configuración a todos los vínculos seleccionados - VERSIÓN CORREGIDA"""
        from Autodesk.Revit.DB import LinkVisibility, ViewDetailLevel, ViewDiscipline
        
        # VALIDACIÓN INICIAL
        if hasattr(self, 'is_template_mode') and self.is_template_mode:
            if not self.selected_views:  # En modo plantilla, selected_views contiene las plantillas
                MessageBox.Show("No hay plantillas seleccionadas", "Error")
                return
        else:
            if not self.selected_links:
                MessageBox.Show("No hay vínculos seleccionados", "Error")
                return
        
        try:
            # NOMBRE DE TRANSACCIÓN SEGÚN MODO
            transaction_name = "Aplicar Custom a plantillas" if (hasattr(self, 'is_template_mode') and self.is_template_mode) else "Aplicar Custom a vínculos"
            
            with revit.TransactionGroup(transaction_name):
                for view in self.selected_views:  # 'view' puede ser una vista o una plantilla
                    trans_name = "Config en plantilla " + view.Name if (hasattr(self, 'is_template_mode') and self.is_template_mode) else "Config en " + view.Name
                    
                    with revit.Transaction(trans_name):
                        # Obtener tipos únicos de los vínculos seleccionados
                        processed_types = set()
                        
                        for link_instance in self.selected_links:
                            link_type_id = link_instance.GetTypeId()
                            
                            # Solo procesar cada tipo una vez
                            if link_type_id not in processed_types:
                                processed_types.add(link_type_id)
                                
                                settings = view.GetLinkOverrides(link_type_id)
                                
                                # Establecer modo Custom
                                settings.LinkVisibilityType = LinkVisibility.Custom
                                
                                # 1. VISTA VINCULADA (LinkedViewId)
                                if self.view_combo.SelectedIndex > 0:
                                    selected_view = self.available_views[self.view_combo.SelectedIndex - 1]
                                    settings.LinkedViewId = selected_view.Id
                                else:
                                    settings.LinkedViewId = DB.ElementId.InvalidElementId
                                
                                # 2. FILTRO DE VISTA (ViewFilterType) - CORREGIDO PARA NONE
                                filter_selection = self.filter_combo.SelectedItem
                                if filter_selection == "<By host view>":
                                    settings.ViewFilterType = LinkVisibility.ByHostView
                                elif filter_selection == "<By linked view>":
                                    settings.ViewFilterType = LinkVisibility.ByLinkView
                                elif filter_selection == "None":
                                    settings.ViewFilterType = LinkVisibility.Custom
                                
                                # 3. RANGO DE VISTA (ViewRange)
                                if hasattr(settings, 'ViewRange'):
                                    range_selection = self.range_combo.SelectedItem
                                    if DB.RevitLinkGraphicsSettings.IsViewRangeSupported(view):
                                        if range_selection == "<By linked view>":
                                            if settings.LinkedViewId != DB.ElementId.InvalidElementId:
                                                settings.ViewRange = LinkVisibility.ByLinkView
                                            else:
                                                settings.ViewRange = LinkVisibility.ByHostView
                                        else:
                                            settings.ViewRange = LinkVisibility.ByHostView
                                
                                # 4. FASE - CORREGIDO
                                phase_selection = self.phase_combo.SelectedItem
                                if phase_selection == "<By host view>":
                                    settings.SetPhase(LinkVisibility.ByHostView, DB.ElementId.InvalidElementId)
                                elif phase_selection == "<By linked view>":
                                    if settings.LinkedViewId != DB.ElementId.InvalidElementId:
                                        settings.SetPhase(LinkVisibility.ByLinkView, DB.ElementId.InvalidElementId)
                                    else:
                                        settings.SetPhase(LinkVisibility.ByHostView, DB.ElementId.InvalidElementId)
                                else:
                                    # Es una fase específica del documento vinculado
                                    phase_index = self.phase_combo.SelectedIndex - 2
                                    if phase_index >= 0 and phase_index < len(self.available_phases):
                                        selected_phase = self.available_phases[phase_index]
                                        settings.SetPhase(LinkVisibility.Custom, selected_phase.Id)
                                
                                # 5. FILTRO DE FASE - CORREGIDO
                                phase_filter_selection = self.phase_filter_combo.SelectedItem
                                if phase_filter_selection == "<By host view>":
                                    settings.SetPhaseFilter(LinkVisibility.ByHostView, DB.ElementId.InvalidElementId)
                                elif phase_filter_selection == "<By linked view>":
                                    if settings.LinkedViewId != DB.ElementId.InvalidElementId:
                                        settings.SetPhaseFilter(LinkVisibility.ByLinkView, DB.ElementId.InvalidElementId)
                                    else:
                                        settings.SetPhaseFilter(LinkVisibility.ByHostView, DB.ElementId.InvalidElementId)
                                elif phase_filter_selection == "None":
                                    settings.SetPhaseFilter(LinkVisibility.Custom, DB.ElementId.InvalidElementId)
                                else:
                                    # Es un filtro específico del documento vinculado
                                    filter_index = self.phase_filter_combo.SelectedIndex - 3
                                    if filter_index >= 0 and filter_index < len(self.available_phase_filters):
                                        selected_filter = self.available_phase_filters[filter_index]
                                        settings.SetPhaseFilter(LinkVisibility.Custom, selected_filter.Id)
                                
                                # 6. NIVEL DE DETALLE - CORREGIDO
                                detail_selection = self.detail_combo.SelectedItem
                                if detail_selection == "<By host view>":
                                    settings.SetViewDetailLevel(LinkVisibility.ByHostView, ViewDetailLevel.Undefined)
                                elif detail_selection == "<By linked view>":
                                    settings.SetViewDetailLevel(LinkVisibility.ByLinkView, ViewDetailLevel.Undefined)
                                elif detail_selection == "Coarse":
                                    settings.SetViewDetailLevel(LinkVisibility.Custom, ViewDetailLevel.Coarse)
                                elif detail_selection == "Medium":
                                    settings.SetViewDetailLevel(LinkVisibility.Custom, ViewDetailLevel.Medium)
                                elif detail_selection == "Fine":
                                    settings.SetViewDetailLevel(LinkVisibility.Custom, ViewDetailLevel.Fine)

                                # 7. DISCIPLINA - CORREGIDO
                                discipline_selection = self.discipline_combo.SelectedItem
                                if discipline_selection == "<By host view>":
                                    settings.SetDiscipline(LinkVisibility.ByHostView, ViewDiscipline.Architectural)
                                elif discipline_selection == "<By linked view>":
                                    settings.SetDiscipline(LinkVisibility.ByLinkView, ViewDiscipline.Architectural)
                                elif discipline_selection == "Architectural":
                                    settings.SetDiscipline(LinkVisibility.Custom, ViewDiscipline.Architectural)
                                elif discipline_selection == "Structural":
                                    settings.SetDiscipline(LinkVisibility.Custom, ViewDiscipline.Structural)
                                elif discipline_selection == "Mechanical":
                                    settings.SetDiscipline(LinkVisibility.Custom, ViewDiscipline.Mechanical)
                                elif discipline_selection == "Electrical":
                                    settings.SetDiscipline(LinkVisibility.Custom, ViewDiscipline.Electrical)
                                elif discipline_selection == "Coordination":
                                    settings.SetDiscipline(LinkVisibility.Custom, ViewDiscipline.Coordination)

                                # 8. RELLENO DE COLOR - Ya está bien pero asegurémonos
                                if hasattr(settings, 'ColorFill'):
                                    color_selection = self.color_combo.SelectedItem
                                    if color_selection == "<By linked view>":
                                        settings.ColorFill = LinkVisibility.ByLinkView
                                    else:  # "<By host view>"
                                        settings.ColorFill = LinkVisibility.ByHostView

                                # 9. ESTILOS DE OBJETOS - Ya está bien pero asegurémonos
                                if hasattr(settings, 'ObjectStyles'):
                                    object_selection = self.object_combo.SelectedItem
                                    if object_selection == "<By linked model>":
                                        settings.ObjectStyles = LinkVisibility.ByLinkView
                                    else:  # "<By host model>"
                                        settings.ObjectStyles = LinkVisibility.ByHostView

                                # 10. VÍNCULOS ANIDADOS - Ya está bien pero asegurémonos
                                if hasattr(settings, 'NestedLinks'):
                                    nested_selection = self.nested_combo.SelectedItem
                                    if nested_selection == "<By linked view>":
                                        settings.NestedLinks = LinkVisibility.ByLinkView
                                    else:  # "<By parent link>"
                                        settings.NestedLinks = LinkVisibility.ByHostView
                                
                                # Aplicar configuración
                                view.SetLinkOverrides(link_type_id, settings)
            
            # Guardar configuración para reutilizar
            config_to_save = {
                "linked_view_index": self.view_combo.SelectedIndex,
                "filter": self.filter_combo.SelectedItem,
                "range": self.range_combo.SelectedItem,
                "phase": self.phase_combo.SelectedItem,
                "phase_filter": self.phase_filter_combo.SelectedItem,
                "detail": self.detail_combo.SelectedItem,
                "discipline": self.discipline_combo.SelectedItem,
                "color": self.color_combo.SelectedItem,
                "object": self.object_combo.SelectedItem,
                "nested": self.nested_combo.SelectedItem
            }
            
            # Obtener nombres de tipos de vínculos (SIN PREFIJOS)
            link_names = []
            for link in self.selected_links:
                link_type = self.doc.GetElement(link.GetTypeId())
                name = DB.Element.Name.GetValue(link_type) if hasattr(DB.Element, 'Name') else link_type.Name
                if name not in link_names:
                    link_names.append(name)

            # Guardar con el flag de modo correcto
            is_template = hasattr(self, 'is_template_mode') and self.is_template_mode
            save_custom_config(config_to_save, link_names, is_template_mode=is_template)
            
            self.DialogResult = DialogResult.OK
            self.Close()
            
        except Exception as ex:
            MessageBox.Show("Error: " + str(ex), "Error")
            import traceback
            print(traceback.format_exc())

# =============================================================================
# FORMULARIO PRINCIPAL CON TABS PARA VISTAS Y PLANTILLAS
# =============================================================================

class AdvancedLinkControlForm(Form):
    def __init__(self):
        self.doc = revit.doc
        self.selected_views = []
        self.selected_templates = []
        self.selected_links = []
        self.selected_link_types = []
        self.link_status_cache = {}
        self.link_groups = {}
        self.setup_form()
        self.load_data()
    
    def setup_form(self):
        """Configurar la interfaz con tabs para vistas y plantillas"""
        self.Text = "Gestión de Visualización de Vínculos"
        self.Size = Size(1200, 1400)
        self.StartPosition = FormStartPosition.CenterScreen
        self.FormBorderStyle = FormBorderStyle.FixedDialog
        self.BackColor = Color.FromArgb(240, 240, 240)
        self.MaximizeBox = False
        
        # Panel de título
        title_panel = Panel()
        title_panel.Location = Point(0, 0)
        title_panel.Size = Size(1200, 50)
        title_panel.BackColor = Color.FromArgb(240, 240, 240)
        self.Controls.Add(title_panel)
        
        title_label = Label()
        title_label.Text = "Gestión de Visualización de Vínculos - Vistas y Plantillas"
        title_label.Font = Font("Arial", 13, FontStyle.Bold)
        title_label.Location = Point(20, 15)
        title_label.Size = Size(1000, 30)
        title_panel.Controls.Add(title_label)
        
        # Tab Control principal
        self.tab_control = TabControl()
        self.tab_control.Location = Point(10, 55)
        self.tab_control.Size = Size(1160, 1230)
        self.tab_control.SelectedIndexChanged += self.on_tab_changed
        self.Controls.Add(self.tab_control)
        
        # Tab de Vistas
        self.views_tab = TabPage()
        self.views_tab.Text = "  VISTAS  "
        self.views_tab.BackColor = Color.White
        self.setup_views_tab()
        self.tab_control.TabPages.Add(self.views_tab)
        
        # Tab de Plantillas
        self.templates_tab = TabPage()
        self.templates_tab.Text = "  PLANTILLAS DE VISTA  "
        self.templates_tab.BackColor = Color.White
        self.setup_templates_tab()
        self.tab_control.TabPages.Add(self.templates_tab)
    
        # Botón APLICAR
        def create_apply_button(x, y):
            btn = Button()
            btn.Text = "APLICAR"
            btn.Location = Point(x, y)
            btn.Size = Size(130, 35)
            btn.Font = Font("Arial", 8, FontStyle.Bold)
            btn.BackColor = Color.FromArgb(150, 150, 150)
            btn.ForeColor = Color.White
            btn.FlatStyle = FlatStyle.Flat
            btn.Click += self.apply_operation
            return btn

        # Botón CERRAR
        def create_cancel_button(x, y):
            btn = Button()
            btn.Text = "CERRAR"
            btn.Location = Point(x, y)
            btn.Size = Size(130, 35)
            btn.Font = Font("Arial", 8, FontStyle.Bold)
            btn.BackColor = Color.FromArgb(150, 150, 150)
            btn.ForeColor = Color.White
            btn.FlatStyle = FlatStyle.Flat
            btn.Click += self.cancel_operation
            return btn

        # ---- Agregar a cada tab ----
        for tab in [self.views_tab, self.templates_tab]:
            tab.Controls.Add(create_apply_button(710, 550))
            tab.Controls.Add(create_cancel_button(870, 550))
        
        # Label de estado
        self.status_label = Label()
        self.status_label.Text = "Listo"
        self.status_label.Location = Point(25, 1300)
        self.status_label.Size = Size(500, 20)
        self.status_label.ForeColor = Color.FromArgb(100, 100, 100)
        self.Controls.Add(self.status_label)
    
    def setup_views_tab(self):
        """Configurar tab de vistas (funcionalidad original)"""
        # GRUPO de Vistas
        views_group = GroupBox()
        views_group.Text = "1. Seleccionar Vistas (sin plantillas)"
        views_group.Location = Point(15, 15)
        views_group.Size = Size(550, 340)
        self.views_tab.Controls.Add(views_group)
        
        self.views_listbox = ListBox()
        self.views_listbox.Location = Point(10, 30)
        self.views_listbox.Size = Size(450, 260)
        self.views_listbox.SelectionMode = SelectionMode.MultiExtended
        self.views_listbox.SelectedIndexChanged += self.on_view_selection_changed
        views_group.Controls.Add(self.views_listbox)
        
        select_all_views_btn = Button()
        select_all_views_btn.Text = "Todas"
        select_all_views_btn.Font = Font("Arial", 7)
        select_all_views_btn.Location = Point(470, 20)
        select_all_views_btn.Size = Size(70, 25)
        select_all_views_btn.Click += self.select_all_views
        views_group.Controls.Add(select_all_views_btn)
        
        clear_views_btn = Button()
        clear_views_btn.Text = "Ninguna"
        clear_views_btn.Font = Font("Arial", 7)
        clear_views_btn.Location = Point(470, 50)
        clear_views_btn.Size = Size(70, 25)
        clear_views_btn.Click += self.clear_views_selection
        views_group.Controls.Add(clear_views_btn)

        self.include_3d_checkbox = CheckBox()
        self.include_3d_checkbox.Text = "Incluir vistas 3D"
        self.include_3d_checkbox.Location = Point(10, 305)
        self.include_3d_checkbox.Size = Size(160, 20)
        self.include_3d_checkbox.CheckedChanged += self.reload_views
        views_group.Controls.Add(self.include_3d_checkbox)

        # Incluir Secciones
        self.include_sections_checkbox = CheckBox()
        self.include_sections_checkbox.Text = "Secciones"
        self.include_sections_checkbox.Location = Point(180, 305)
        self.include_sections_checkbox.Size = Size(140, 20)
        self.include_sections_checkbox.CheckedChanged += self.reload_views
        views_group.Controls.Add(self.include_sections_checkbox)

        # Incluir Elevaciones
        self.include_elevations_checkbox = CheckBox()
        self.include_elevations_checkbox.Text = "Elevaciones"
        self.include_elevations_checkbox.Location = Point(330, 305)
        self.include_elevations_checkbox.Size = Size(150, 20)
        self.include_elevations_checkbox.CheckedChanged += self.reload_views
        views_group.Controls.Add(self.include_elevations_checkbox)
        
        # GRUPO de Vínculos (para vistas)
        links_group = GroupBox()
        links_group.Text = "2. Seleccionar Vínculos y Emplazamientos"
        links_group.Location = Point(580, 15)
        links_group.Size = Size(550, 340)
        self.views_tab.Controls.Add(links_group)
        
        # TreeView para mostrar jerarquía de archivos y emplazamientos
        self.links_treeview = TreeView()
        self.links_treeview.Location = Point(10, 30)
        self.links_treeview.Size = Size(450, 255)
        self.links_treeview.CheckBoxes = True
        self.links_treeview.AfterCheck += self.on_treenode_checked
        links_group.Controls.Add(self.links_treeview)
        
        select_all_links_btn = Button()
        select_all_links_btn.Text = "Todos"
        select_all_links_btn.Font = Font("Arial", 7)
        select_all_links_btn.Location = Point(470, 20)
        select_all_links_btn.Size = Size(70, 25)
        select_all_links_btn.Click += self.select_all_links_tree
        links_group.Controls.Add(select_all_links_btn)
        
        clear_links_btn = Button()
        clear_links_btn.Text = "Ninguno"
        clear_links_btn.Font = Font("Arial", 7)
        clear_links_btn.Location = Point(470, 50)
        clear_links_btn.Size = Size(70, 25)
        clear_links_btn.Click += self.clear_links_tree_selection
        links_group.Controls.Add(clear_links_btn)

        # Botón Expandir
        expand_btn = Button()
        expand_btn.Text = "Expandir"
        expand_btn.Font = Font("Arial", 7)
        expand_btn.Location = Point(470, 80)
        expand_btn.Size = Size(70, 25)
        expand_btn.Click += lambda s,e: self.links_treeview.ExpandAll()
        links_group.Controls.Add(expand_btn)

        # Botón Contraer
        collapse_btn = Button()
        collapse_btn.Text = "Contraer"
        collapse_btn.Font = Font("Arial", 7)
        collapse_btn.Location = Point(470, 110)
        collapse_btn.Size = Size(70, 25)
        collapse_btn.Click += lambda s,e: self.links_treeview.CollapseAll()
        links_group.Controls.Add(collapse_btn)

        # Info label
        info_label = Label()
        info_label.Text = "⚠ Los vínculos NO seleccionados serán OCULTADOS"
        info_label.Location = Point(10, 300)
        info_label.Size = Size(450, 20)
        info_label.ForeColor = Color.FromArgb(200, 100, 0)
        links_group.Controls.Add(info_label)

        # GRUPO de Configuración Custom
        custom_group = GroupBox()
        custom_group.Text = "3. Configuración de visualización de vínculos RVT   ᒥ Básicos ᒣ"
        custom_group.Location = Point(15, 380)
        custom_group.Size = Size(550, 120)
        self.views_tab.Controls.Add(custom_group)

        custom_info_label = Label()
        custom_info_label.Text = "◌ Por vista de anfitrión            ◌ Por vista vinculada              ⦿ Personalizada"
        custom_info_label.Location = Point(10, 30)
        custom_info_label.Size = Size(510, 20)
        custom_info_label.Font = Font("Arial", 7)
        custom_info_label.ForeColor = Color.FromArgb(100, 100, 100)
        custom_group.Controls.Add(custom_info_label)

        # Botón para abrir configuración Custom
        config_custom_btn = Button()
        config_custom_btn.Text = "Configuración personalizada"
        config_custom_btn.Location = Point(285, 65)
        config_custom_btn.Size = Size(250, 40)
        config_custom_btn.Click += self.open_custom_config
        custom_group.Controls.Add(config_custom_btn)
        
        # NUEVO: Botón para restablecer a Por vista de anfitrión
        reset_to_host_btn = Button()
        reset_to_host_btn.Text = "Restablecer a vista anfitrión"
        reset_to_host_btn.Location = Point(15, 65)
        reset_to_host_btn.Size = Size(250, 40)
        reset_to_host_btn.Click += self.reset_to_host_view
        custom_group.Controls.Add(reset_to_host_btn)
        
        # GRUPO Visibilidad VISTAS
        quick_group = GroupBox()
        quick_group.Text = "4. Visibilidad"
        quick_group.Location = Point(15, 520)
        quick_group.Size = Size(550, 80)
        self.views_tab.Controls.Add(quick_group)
        
        analyze_btn = Button()
        analyze_btn.Text = "Analizar Visibilidad"
        analyze_btn.Location = Point(180, 25)
        analyze_btn.Size = Size(200, 40)
        analyze_btn.Click += self.analyze_visibility
        quick_group.Controls.Add(analyze_btn)

        # 6. Resultado del Analisis (panel VISTAS)
        analysis_group = GroupBox()
        analysis_group.Text = "5. Resultado del Analisis"
        analysis_group.Location = Point(15, 615)
        analysis_group.Size = Size(1115, 560)
        self.views_tab.Controls.Add(analysis_group)
        # Ventana VISTAS
        self.analysis_box_views = RichTextBox()
        self.analysis_box_views.Location = Point(10, 30)
        self.analysis_box_views.Size = Size(1095, 520)
        self.analysis_box_views.ReadOnly = True
        self.analysis_box_views.BackColor = Color.White
        self.analysis_box_views.WordWrap = False
        self.analysis_box_views.DetectUrls = False
        self.analysis_box_views.AcceptsTab = False
        self.analysis_box_views.Font = Font("Consolas", 8.5, FontStyle.Regular)
        
        import System
        self.analysis_box_views.ScrollBars = System.Windows.Forms.RichTextBoxScrollBars.Both

        analysis_group.Controls.Add(self.analysis_box_views)
    
    def setup_templates_tab(self):
        """Configurar tab de plantillas de vista"""
        # Grupo de Plantillas
        templates_group = GroupBox()
        templates_group.Text = "1. Seleccionar Plantillas de Vista"
        templates_group.Location = Point(15, 15)
        templates_group.Size = Size(550, 340)
        self.templates_tab.Controls.Add(templates_group)
        
        self.templates_listbox = ListBox()
        self.templates_listbox.Location = Point(10, 30)
        self.templates_listbox.Size = Size(450, 260)
        self.templates_listbox.SelectionMode = SelectionMode.MultiExtended
        self.templates_listbox.SelectedIndexChanged += self.on_template_selection_changed  # <-- AGREGAR ESTA LÍNEA
        templates_group.Controls.Add(self.templates_listbox)
        
        select_all_templates_btn = Button()
        select_all_templates_btn.Text = "Todas"
        select_all_templates_btn.Font = Font("Arial", 7)
        select_all_templates_btn.Location = Point(470, 20)
        select_all_templates_btn.Size = Size(70, 25)
        select_all_templates_btn.Click += self.select_all_templates
        templates_group.Controls.Add(select_all_templates_btn)
        
        clear_templates_btn = Button()
        clear_templates_btn.Text = "Ninguna"
        clear_templates_btn.Font = Font("Arial", 7)
        clear_templates_btn.Location = Point(470, 50)
        clear_templates_btn.Size = Size(70, 25)
        clear_templates_btn.Click += self.clear_templates_selection
        templates_group.Controls.Add(clear_templates_btn)
        
        # Contador de plantillas
        self.templates_count_label = Label()
        self.templates_count_label.Text = "0 plantillas disponibles"
        self.templates_count_label.Location = Point(10, 300)
        self.templates_count_label.Size = Size(200, 20)
        self.templates_count_label.ForeColor = Color.Gray
        templates_group.Controls.Add(self.templates_count_label)
        
        # Grupo de Tipos de Vínculos (para plantillas)
        link_types_group = GroupBox()
        link_types_group.Text = "2. Seleccionar Vínculos a Mantener VISIBLES"
        link_types_group.Location = Point(580, 15)
        link_types_group.Size = Size(550, 340)
        self.templates_tab.Controls.Add(link_types_group)
        
        self.link_types_listbox = CheckedListBox()
        self.link_types_listbox.Location = Point(10, 30)
        self.link_types_listbox.Size = Size(450, 276)
        self.link_types_listbox.CheckOnClick = True  # <-- AGREGAR ESTA LÍNEA
        link_types_group.Controls.Add(self.link_types_listbox)
        
        select_all_types_btn = Button()
        select_all_types_btn.Text = "Todos"
        select_all_types_btn.Font = Font("Arial", 7)
        select_all_types_btn.Location = Point(470, 20)
        select_all_types_btn.Size = Size(70, 25)
        select_all_types_btn.Click += self.select_all_link_types
        link_types_group.Controls.Add(select_all_types_btn)
        
        clear_types_btn = Button()
        clear_types_btn.Text = "Ninguno"
        clear_types_btn.Font = Font("Arial", 7)
        clear_types_btn.Location = Point(470, 50)
        clear_types_btn.Size = Size(70, 25)
        clear_types_btn.Click += self.clear_link_types_selection
        link_types_group.Controls.Add(clear_types_btn)

        # Info label
        info_label = Label()
        info_label.Text = "⚠ Los vínculos NO seleccionados serán OCULTADOS"
        info_label.Location = Point(10, 300)
        info_label.Size = Size(450, 20)
        info_label.ForeColor = Color.FromArgb(200, 100, 0)
        link_types_group.Controls.Add(info_label)

        # GRUPO de Configuración Custom (PLANTILLAS)
        custom_group_templates = GroupBox()
        custom_group_templates.Text = "3. Configuración de visualización de vínculos RVT   ᒥ Básicos ᒣ"
        custom_group_templates.Location = Point(15, 380)
        custom_group_templates.Size = Size(550, 120)
        self.templates_tab.Controls.Add(custom_group_templates)

        custom_info_label_templates = Label()
        custom_info_label_templates.Text = "◌ Por vista de anfitrión            ◌ Por vista vinculada              ⦿ Personalizada"
        custom_info_label_templates.Location = Point(10, 30)
        custom_info_label_templates.Size = Size(510, 20)
        custom_info_label_templates.Font = Font("Arial", 7)
        custom_info_label_templates.ForeColor = Color.FromArgb(100, 100, 100)
        custom_group_templates.Controls.Add(custom_info_label_templates)

        # Botón para abrir configuración Custom para plantillas
        config_custom_templates_btn = Button()
        config_custom_templates_btn.Text = "Configuración personalizada"
        config_custom_templates_btn.Location = Point(285, 65)
        config_custom_templates_btn.Size = Size(250, 40)
        config_custom_templates_btn.Click += self.open_custom_config_for_templates
        custom_group_templates.Controls.Add(config_custom_templates_btn)

        # Botón para restablecer a Por vista de anfitrión para plantillas
        reset_to_host_templates_btn = Button()
        reset_to_host_templates_btn.Text = "Restablecer a vista anfitrión"
        reset_to_host_templates_btn.Location = Point(15, 65)
        reset_to_host_templates_btn.Size = Size(250, 40)
        reset_to_host_templates_btn.Click += self.reset_to_host_view_templates
        custom_group_templates.Controls.Add(reset_to_host_templates_btn)

        # GRUPO de Opciones de control TEMPLATES)
        operation_group_temp = GroupBox()
        operation_group_temp.Text = "4.Gestión de plantillas"
        operation_group_temp.Location = Point(580, 380)
        operation_group_temp.Size = Size(550, 120)
        self.templates_tab.Controls.Add(operation_group_temp)

        custom_info_label_templates2 = Label()
        custom_info_label_templates2.Text = "Visualización de vistas con plantillas"
        custom_info_label_templates2.Location = Point(10, 30)
        custom_info_label_templates2.Size = Size(510, 20)
        custom_info_label_templates2.Font = Font("Arial", 7)
        custom_info_label_templates2.ForeColor = Color.FromArgb(100, 100, 100)
        operation_group_temp.Controls.Add(custom_info_label_templates2)

        # Botón Reporte de uso
        report_btn = Button()
        report_btn.Text = "Plantillas en uso"
        report_btn.Location = Point(15, 65)
        report_btn.Size = Size(170, 40)
        report_btn.Font = Font("Arial", 9)
        report_btn.Click += self.generate_template_report
        operation_group_temp.Controls.Add(report_btn)

        # Botón Analizar plantillas sin uso
        analyze_unused_btn = Button()
        analyze_unused_btn.Text = "Plantillas sin uso"
        analyze_unused_btn.Location = Point(193, 65)
        analyze_unused_btn.Size = Size(170, 40)
        analyze_unused_btn.Font = Font("Arial", 9)
        analyze_unused_btn.Click += self.analyze_unused_templates
        operation_group_temp.Controls.Add(analyze_unused_btn)

        # Botón limpiar plantillas sin uso
        purge_unused_btn = Button()
        purge_unused_btn.Text = "Limpiar sin uso"
        purge_unused_btn.Location = Point(370, 65)
        purge_unused_btn.Size = Size(170, 40)
        purge_unused_btn.Font = Font("Arial", 9)
        purge_unused_btn.BackColor = Color.FromArgb(255, 200, 200)
        purge_unused_btn.Click += self.purge_unused_templates
        operation_group_temp.Controls.Add(purge_unused_btn)

        # GRUPO Visibilidad TEMPLATE
        quick_group_temp = GroupBox()
        quick_group_temp.Text = "5. Visibilidad"
        quick_group_temp.Location = Point(15, 520)
        quick_group_temp.Size = Size(550, 80)
        self.templates_tab.Controls.Add(quick_group_temp)

        # Botón Analizar (Plantillas)
        analyze_tpl_btn = Button()
        analyze_tpl_btn.Text = "Analizar Visibilidad"
        analyze_tpl_btn.Location = Point(180, 25)
        analyze_tpl_btn.Size = Size(200, 40)
        analyze_tpl_btn.Click += self.analyze_visibility
        quick_group_temp.Controls.Add(analyze_tpl_btn)

        # ---- 6) Resultado del Análisis (PLANTILLAS) ----
        self.templates_tab.AutoScroll = True
        analysis_group_tpl = GroupBox()
        analysis_group_tpl.Text = "6. Resultado del Analisis"
        analysis_group_tpl.Location = Point(15, 615)
        analysis_group_tpl.Size = Size(1115, 560)
        self.templates_tab.Controls.Add(analysis_group_tpl)

        #------ Ventana (PLANTILLAS) ----
        self.analysis_box_templates = RichTextBox()
        self.analysis_box_templates.Location = Point(10, 30)
        self.analysis_box_templates.Size = Size(1095, 520)
        self.analysis_box_templates.ReadOnly = True
        self.analysis_box_templates.BackColor = Color.White
        self.analysis_box_templates.WordWrap = False
        self.analysis_box_templates.DetectUrls = False
        self.analysis_box_templates.AcceptsTab = False
        self.analysis_box_templates.Font = Font("Consolas", 8.5, FontStyle.Regular)

        import System
        self.analysis_box_templates.ScrollBars = System.Windows.Forms.RichTextBoxScrollBars.Both

        analysis_group_tpl.Controls.Add(self.analysis_box_templates)
        analysis_group_tpl.BringToFront()
        
    def on_tab_changed(self, sender, e):
        """Evento cuando se cambia de tab"""
        if self.tab_control.SelectedTab == self.templates_tab:
            self.status_label.Text = "Modo Plantillas - Los cambios afectarán a todas las vistas que usen estas plantillas"
        else:
            self.status_label.Text = "Modo Vistas - Los cambios solo afectarán a las vistas seleccionadas"
    
    def load_data(self):
        """Cargar vistas, plantillas y vínculos"""
        self.reload_views(None, None)
        self.load_links_with_placements()  # Usar el nuevo método
        # Mantén también el viejo si lo necesitas para compatibilidad:
        self.links_data = list(DB.FilteredElementCollector(self.doc).OfClass(DB.RevitLinkInstance))
        self.load_templates()
        self.load_link_types()
    
    def _is_untemplated(self, view):
        """True si la vista NO tiene plantilla aplicada."""
        try:
            return view.ViewTemplateId == DB.ElementId.InvalidElementId
        except:
            return True

    def reload_views(self, sender, e):
        """Recargar lista de vistas (solo SIN plantilla)."""
        self.views_listbox.Items.Clear()
        self.views_data = []

        # Plantas
        all_views = list(DB.FilteredElementCollector(self.doc).OfClass(DB.ViewPlan))
        floor_plans = [v for v in all_views
                    if v.ViewType == DB.ViewType.FloorPlan
                    and not v.IsTemplate
                    and self._is_untemplated(v)]
        for view in floor_plans:
            self.views_listbox.Items.Add("[PLANTA] " + view.Name)
            self.views_data.append(view)

        # 3D
        if hasattr(self, 'include_3d_checkbox') and self.include_3d_checkbox.Checked:
            views_3d = list(DB.FilteredElementCollector(self.doc).OfClass(DB.View3D))
            for view in views_3d:
                if (not view.IsTemplate) and self._is_untemplated(view):
                    self.views_listbox.Items.Add("[3D] " + view.Name)
                    self.views_data.append(view)

        # Secciones
        if hasattr(self, 'include_sections_checkbox') and self.include_sections_checkbox.Checked:
            all_sections = list(DB.FilteredElementCollector(self.doc).OfClass(DB.ViewSection))
            for view in all_sections:
                if (not view.IsTemplate
                    and view.ViewType == DB.ViewType.Section
                    and self._is_untemplated(view)):
                    self.views_listbox.Items.Add("[SECCION] " + view.Name)
                    self.views_data.append(view)

        # Elevaciones
        if hasattr(self, 'include_elevations_checkbox') and self.include_elevations_checkbox.Checked:
            all_elevations = list(DB.FilteredElementCollector(self.doc).OfClass(DB.ViewSection))
            for view in all_elevations:
                if (not view.IsTemplate
                    and view.ViewType == DB.ViewType.Elevation
                    and self._is_untemplated(view)):
                    self.views_listbox.Items.Add("[ELEVACION] " + view.Name)
                    self.views_data.append(view)
    
    def load_templates(self):
        """Cargar plantillas de vista"""
        self.templates_listbox.Items.Clear()
        self.templates_data = []
        
        # Obtener todas las vistas y filtrar plantillas
        todas_las_vistas = DB.FilteredElementCollector(self.doc).OfClass(DB.View).ToElements()
        plantillas = sorted([v for v in todas_las_vistas if v.IsTemplate], key=lambda x: x.Name)
        
        for template in plantillas:
            # Identificar tipo de plantilla
            view_type = template.ViewType
            prefix = ""
            if view_type == DB.ViewType.FloorPlan:
                prefix = "[PLANTA] "
            elif view_type == DB.ViewType.CeilingPlan:
                prefix = "[TECHO] "
            elif view_type == DB.ViewType.Section:
                prefix = "[SECCIÓN] "
            elif view_type == DB.ViewType.Elevation:
                prefix = "[ELEVACIÓN] "
            elif view_type == DB.ViewType.ThreeD:
                prefix = "[3D] "
            elif view_type == DB.ViewType.DraftingView:
                prefix = "[DIBUJO] "
            else:
                prefix = "[" + str(view_type) + "] "
            
            self.templates_listbox.Items.Add(prefix + template.Name)
            self.templates_data.append(template)
        
        # Actualizar contador
        self.templates_count_label.Text = "{0} plantillas disponibles".format(len(plantillas))
    
    def load_link_types(self):
        """Cargar tipos de vínculos para plantillas con información de emplazamientos"""
        self.link_types_listbox.Items.Clear()
        self.link_types_data = []
        
        # Obtener todos los tipos de vínculos
        todos_los_vinculos = DB.FilteredElementCollector(self.doc).OfClass(DB.RevitLinkType).ToElements()
        
        # Obtener todas las instancias para contar emplazamientos
        all_instances = list(DB.FilteredElementCollector(self.doc).OfClass(DB.RevitLinkInstance))
        
        # Ordenar por nombre
        vinculos_ordenados = sorted(todos_los_vinculos, 
                                key=lambda x: DB.Element.Name.GetValue(x) if hasattr(DB.Element, 'Name') else x.Name)
        
        for link_type in vinculos_ordenados:
            try:
                nombre = DB.Element.Name.GetValue(link_type) if hasattr(DB.Element, 'Name') else link_type.Name
                
                # Contar cuántas instancias (emplazamientos) tiene este tipo
                instances_count = len([inst for inst in all_instances if inst.GetTypeId() == link_type.Id])
                
                # Agregar información de emplazamientos si hay más de uno
                if instances_count > 1:
                    nombre_display = "{0} ({1})".format(nombre, instances_count)
                elif instances_count == 1:
                    nombre_display = nombre
                else:
                    nombre_display = "{0} (no cargado)".format(nombre)
                
                self.link_types_listbox.Items.Add(nombre_display)
                self.link_types_data.append(link_type)
            except:
                self.link_types_listbox.Items.Add("Vínculo " + str(link_type.Id.IntegerValue))
                self.link_types_data.append(link_type)
    
    def load_links_with_status(self):
        """Cargar vínculos con información de estado"""
        link_instances = list(DB.FilteredElementCollector(self.doc).OfClass(DB.RevitLinkInstance))
        
        self.links_data = []
        self.link_names = []
        
        # Obtener vista activa para mostrar estado
        active_view = self.doc.ActiveView
        
        for link in link_instances:
            try:
                # Obtener nombre
                linked_doc = link.GetLinkDocument()
                if linked_doc:
                    link_name = linked_doc.Title
                else:
                    link_type = self.doc.GetElement(link.GetTypeId())
                    link_name = link_type.Name if link_type else "Vínculo " + str(link.Id.IntegerValue)
                self.link_types_listbox.Items.Add(nombre)
                self.link_names.append(display_name)
                self.links_data.append(link)
                
            except:
                self.links_listbox.Items.Add("⚪ Vínculo " + str(link.Id.IntegerValue))
                self.link_names.append("Vínculo " + str(link.Id.IntegerValue))
                self.links_data.append(link)
    
    def apply_template_filter(self, sender, e):
        """Aplicar filtro a las plantillas"""
        pattern = self.template_filter_textbox.Text.lower()
        if not pattern:
            return
        
        self.templates_listbox.ClearSelected()
        count = 0
        for i in range(self.templates_listbox.Items.Count):
            if pattern in self.templates_listbox.Items[i].lower():
                self.templates_listbox.SetSelected(i, True)
                count += 1
        
        self.status_label.Text = "Filtro aplicado: {0} plantillas seleccionadas".format(count)
    
    def apply_preset_filter(self, pattern):
        """Aplicar filtro preset para tipos de vínculos"""
        count = 0
        for i in range(self.link_types_listbox.Items.Count):
            item_text = self.link_types_listbox.Items[i]
            if pattern.lower() in item_text.lower():
                self.link_types_listbox.SetItemChecked(i, True)
                count += 1
            else:
                self.link_types_listbox.SetItemChecked(i, False)
        
        self.status_label.Text = "Preset '{0}' aplicado: {1} vínculos seleccionados".format(pattern, count)
    
    def select_all_views(self, sender, e):
        """Seleccionar todas las vistas"""
        for i in range(self.views_listbox.Items.Count):
            self.views_listbox.SetSelected(i, True)
    
    def clear_views_selection(self, sender, e):
        """Limpiar selección de vistas"""
        self.views_listbox.ClearSelected()
    
    def select_all_links(self, sender, e):
        """Seleccionar todos los vínculos"""
        for i in range(self.links_listbox.Items.Count):
            self.links_listbox.SetSelected(i, True)
    
    def clear_links_selection(self, sender, e):
        """Limpiar selección de vínculos"""
        self.links_listbox.ClearSelected()
    
    def select_all_templates(self, sender, e):
        """Seleccionar todas las plantillas"""
        for i in range(self.templates_listbox.Items.Count):
            self.templates_listbox.SetSelected(i, True)
    
    def clear_templates_selection(self, sender, e):
        """Limpiar selección de plantillas"""
        self.templates_listbox.ClearSelected()
    
    def select_all_link_types(self, sender, e):
        """Seleccionar todos los tipos de vínculos"""
        for i in range(self.link_types_listbox.Items.Count):
            self.link_types_listbox.SetItemChecked(i, True)
    
    def clear_link_types_selection(self, sender, e):
        """Limpiar selección de tipos de vínculos"""
        for i in range(self.link_types_listbox.Items.Count):
            self.link_types_listbox.SetItemChecked(i, False)

    def on_treenode_checked(self, sender, e):
        """Manejar el check de nodos en el TreeView"""
        node = e.Node
        
        # Si es un nodo padre (archivo), cambiar todos sus hijos
        if node.Nodes.Count > 0:
            for child in node.Nodes:
                child.Checked = node.Checked
        
        # Si es un nodo hijo, verificar si todos los hermanos están checked
        if node.Parent:
            all_checked = True
            any_checked = False
            for sibling in node.Parent.Nodes:
                if sibling.Checked:
                    any_checked = True
                else:
                    all_checked = False
            
            # Actualizar visual del padre (sin disparar el evento)
            self.links_treeview.AfterCheck -= self.on_treenode_checked
            if all_checked:
                node.Parent.Checked = True
            elif not any_checked:
                node.Parent.Checked = False
            self.links_treeview.AfterCheck += self.on_treenode_checked

    def load_links_with_placements(self):
        link_instances = list(DB.FilteredElementCollector(self.doc).OfClass(DB.RevitLinkInstance))
        
        self.link_groups = group_links_by_file(link_instances)
        
        self.links_treeview.Nodes.Clear()
        
        active_view = self.doc.ActiveView
        
        for file_name in sorted(self.link_groups.keys()):
            instances = self.link_groups[file_name]
            
            file_node = TreeNode()
            
            # Quitar .rvt del nombre del archivo en el TreeView
            file_name_clean = file_name.replace(".rvt", "").replace(".RVT", "")
            if len(instances) > 1:
                file_node.Text = "{0} ({1})".format(file_name_clean, len(instances))
            else:
                file_node.Text = file_name_clean
            
            file_node.Tag = file_name
            
            for i, instance_data in enumerate(instances):
                instance = instance_data["instance"]
                info = instance_data["info"]
                
                # Usar el nombre limpio del emplazamiento (ya viene limpio de get_link_instance_info)
                if info["placement_name"]:
                    placement_text = info["placement_name"]
                else:
                    if len(instances) > 1:
                        placement_text = "Emplazamiento {0}".format(i + 1)
                    else:
                        placement_text = "Principal"
                
                if info.get("workset_name"):
                    placement_text += " [Workset: {0}]".format(info["workset_name"])
                
                child_node = TreeNode(placement_text)
                child_node.Tag = instance
                file_node.Nodes.Add(child_node)
            
            self.links_treeview.Nodes.Add(file_node)
        
    def select_all_links_tree(self, sender, e):
        """Seleccionar todos los nodos del TreeView"""
        for node in self.links_treeview.Nodes:
            node.Checked = True
            for child in node.Nodes:
                child.Checked = True

    def clear_links_tree_selection(self, sender, e):
        """Limpiar selección del TreeView"""
        for node in self.links_treeview.Nodes:
            node.Checked = False
            for child in node.Nodes:
                child.Checked = False

    def get_selected_link_instances(self):
        """Obtener las instancias de vínculos seleccionadas del TreeView"""
        selected = []
        
        for file_node in self.links_treeview.Nodes:
            for child_node in file_node.Nodes:
                if child_node.Checked and child_node.Tag:
                    selected.append(child_node.Tag)
        
        return selected 

    def get_selected_items(self):
        """Obtener elementos seleccionados según el tab activo"""
        if self.tab_control.SelectedTab == self.templates_tab:
            # Modo plantillas
            selected_templates = []
            for i in self.templates_listbox.SelectedIndices:
                selected_templates.append(self.templates_data[i])
            
            selected_link_types = []
            for i in range(self.link_types_listbox.Items.Count):
                if self.link_types_listbox.GetItemChecked(i):
                    selected_link_types.append(self.link_types_data[i])
            
            return selected_templates, selected_link_types, "templates"
        else:
            # Modo vistas
            selected_views = []
            for i in self.views_listbox.SelectedIndices:
                selected_views.append(self.views_data[i])
            
            selected_links = self.get_selected_link_instances()
            
            return selected_views, selected_links, "views"

    def analyze_visibility(self, sender, e):
        """Analizar visibilidad detallada"""
        items1, items2, mode = self.get_selected_items()
        
        if mode == "templates":
            self.analyze_templates_visibility(items1, items2)
        else:
            self.analyze_views_visibility(items1, items2)
    
    def analyze_templates_visibility(self, selected_templates, selected_link_types):
        if not selected_templates:
            MessageBox.Show("Selecciona al menos una plantilla",
                            "Error", MessageBoxButtons.OK, MessageBoxIcon.Warning)
            return

        # limpiar panel
        try:
            self.analysis_box_templates.Clear()
            self.analysis_box_templates.Focus()
            self.analysis_box_templates.ScrollToCaret()
        except:
            pass

        def _append_tpl(text, color=None, bold=False, nl=True):
            try:
                rtb = self.analysis_box_templates
                rtb.SelectionStart = rtb.TextLength
                rtb.SelectionLength = 0
                rtb.SelectionColor = color if color else Color.Black
                rtb.SelectionFont  = Font(rtb.Font, FontStyle.Bold if bold else FontStyle.Regular)
                rtb.AppendText(text + ("\r\n" if nl else ""))
                rtb.SelectionColor = Color.Black
                rtb.SelectionFont  = Font(rtb.Font, FontStyle.Regular)
                rtb.ScrollToCaret()
            except:
                pass

        def log(s): _append_tpl(s, None, False, True)

        # cabecera
        log("="*80)
        log("ANÁLISIS DE VISIBILIDAD - PLANTILLAS DE VISTA")
        log("="*80)

        # Obtener todas las instancias para verificar configuración Custom
        all_instances = list(DB.FilteredElementCollector(self.doc).OfClass(DB.RevitLinkInstance))
        all_link_types = self.link_types_data

        for template in selected_templates:
            log("")
            _append_tpl("Plantilla: ", None, True, False)
            _append_tpl(template.Name, Color.FromArgb(0, 0, 200), True, True)
            log("-"*60)
            
            # Mostrar vínculos con el mismo formato que en vistas
            for link_type in all_link_types:
                try:
                    nombre = DB.Element.Name.GetValue(link_type) if hasattr(DB.Element, 'Name') else link_type.Name
                    is_hidden = link_type.IsHidden(template)
                    
                    # Formato idéntico al de vistas
                    _append_tpl("📁 ", None, False, False)
                    _append_tpl(nombre, Color.FromArgb(0, 0, 150), True, False)
                    
                    if is_hidden:
                        color = Color.FromArgb(200, 0, 0)
                        estado_text = "OCULTO"
                    else:
                        color = Color.FromArgb(0, 128, 0)
                        estado_text = "VISIBLE"
                    
                    _append_tpl(" [", Color.Gray, False, False)
                    _append_tpl(estado_text, color, True, False)
                    _append_tpl("]", Color.Gray, False, True)
                    
                    # Mostrar configuración Custom si está visible
                    if not is_hidden:
                        # Buscar una instancia para obtener configuración
                        for instance in all_instances:
                            if instance.GetTypeId() == link_type.Id:
                                try:
                                    custom_settings = get_link_custom_settings(template, instance)
                                    
                                    if custom_settings.get("mode") == "Custom":
                                        log("")  # Espacio antes de la configuración
                                        _append_tpl("    ⚙ CONFIGURACIÓN CUSTOM:", Color.FromArgb(100, 100, 200), True, True)
                                        
                                        # Mostrar cada configuración igual que en vistas
                                        config_items = [
                                            ("Vista vinculada", custom_settings.get("linked_view", "Ninguna")),
                                            ("Filtros", custom_settings.get("view_filters", "N/A")),
                                            ("Rango", custom_settings.get("view_range", "N/A")),
                                            ("Fase", custom_settings.get("phase", "N/A")),
                                            ("Filtro fase", custom_settings.get("phase_filter", "N/A")),
                                            ("Detalle", custom_settings.get("detail_level", "N/A")),
                                            ("Disciplina", custom_settings.get("discipline", "N/A")),
                                            ("Relleno color", custom_settings.get("color_fill", "N/A")),
                                            ("Estilos", custom_settings.get("object_styles", "N/A")),
                                            ("Vínculos anidados", custom_settings.get("nested_links", "N/A"))
                                        ]
                                        
                                        for label, value in config_items:
                                            if value != "N/A" and value != "Por vista anfitrión":
                                                _append_tpl("      • {0}: ".format(label), Color.Gray, False, False)
                                                _append_tpl(value, Color.FromArgb(50, 50, 150), False, True)
                                    
                                    elif custom_settings.get("mode") == "Por vista vinculada":
                                        log("")
                                        _append_tpl("    ⚙ Modo: Por vista vinculada", Color.FromArgb(100, 100, 200), False, True)
                                    
                                except:
                                    pass
                                break
                    
                    log("")  # Espacio entre vínculos
                    
                except Exception as ex:
                    log("  Error: " + str(ex))
            
            # Sección de vistas que usan la plantilla
            log("")
            log("Vistas que usan esta plantilla:")
            
            try:
                views_using_tpl = []
                col = DB.FilteredElementCollector(self.doc).OfClass(DB.View)
                for v in col:
                    if (not v.IsTemplate) and (v.ViewTemplateId == template.Id):
                        views_using_tpl.append(v.Name)
            except:
                views_using_tpl = []

            if views_using_tpl:
                for view_name in sorted(views_using_tpl)[:30]:
                    log("  • " + view_name)
                if len(views_using_tpl) > 30:
                    log("  ... y {0} vistas más".format(len(views_using_tpl) - 30))
                log("")
                _append_tpl("Total: {0} vista(s)".format(len(views_using_tpl)), Color.Gray, False, True)
            else:
                log("  (No hay vistas que usen esta plantilla)")
        
        log("="*80)
        log("Fin del análisis")

    def analyze_views_visibility(self, selected_views, selected_links):
        """Analizar visibilidad en vistas - muestra TODOS los vínculos"""
        if not selected_views:
            selected_views = [self.doc.ActiveView] if self.doc.ActiveView else []
        
        if not selected_views or selected_views[0].ViewType == DB.ViewType.Schedule:
            MessageBox.Show("Selecciona al menos una vista válida",
                            "Error", MessageBoxButtons.OK, MessageBoxIcon.Warning)
            return

        # Limpia el panel de resultados
        try:
            if hasattr(self, "analysis_box_views") and self.analysis_box_views:
                self.analysis_box_views.Clear()
        except:
            pass

        def _append_text(text, color=None, bold=False, newline=True):
            try:
                rtb = self.analysis_box_views
                rtb.SelectionStart = rtb.TextLength
                rtb.SelectionLength = 0
                rtb.SelectionColor = color if color else Color.Black
                rtb.SelectionFont = Font(rtb.Font, FontStyle.Bold if bold else FontStyle.Regular)
                rtb.AppendText(text + ("\r\n" if newline else ""))
                rtb.SelectionColor = Color.Black
                rtb.SelectionFont = Font(rtb.Font, FontStyle.Regular)
                rtb.ScrollToCaret()
            except:
                pass

        def log(line):
            _append_text(line, None, False, True)

        # Obtener TODOS los vínculos del proyecto (ignorar selección)
        all_link_instances = list(DB.FilteredElementCollector(self.doc).OfClass(DB.RevitLinkInstance))
        
        # Agrupar por archivo para mostrar jerarquía
        link_groups = group_links_by_file(all_link_instances)

        # Cabecera del informe
        log("="*80)
        log("ANÁLISIS DE VISIBILIDAD - TODOS LOS VÍNCULOS Y EMPLAZAMIENTOS")
        log("="*80)

        for view in selected_views:
            log("")
            _append_text("Vista: ", None, True, False)
            _append_text(view.Name, Color.FromArgb(0, 0, 200), True, True)
            log("-"*60)
            
            # Analizar por archivo y emplazamiento (estructura similar al TreeView)
            for file_name in sorted(link_groups.keys()):
                instances = link_groups[file_name]
                
                # Mostrar nombre del archivo
                _append_text("📁 ", None, False, False)
                _append_text(file_name, Color.FromArgb(0, 0, 150), True, False)
                
                if len(instances) > 1:
                    _append_text(" ({0} emplazamientos)".format(len(instances)), Color.Gray, False, True)
                else:
                    log("")
                
                # PRIMERO: Mostrar cada emplazamiento
                for i, instance_data in enumerate(instances):
                    instance = instance_data["instance"]
                    info = instance_data["info"]
                    
                    # Usar el nombre del emplazamiento ya limpio
                    placement_name = info["placement_name"] if info["placement_name"] else "Emplazamiento {0}".format(i + 1)
                    
                    is_hidden = instance.IsHidden(view)
                    if is_hidden:
                        color = Color.FromArgb(200, 0, 0)
                        estado_text = "OCULTO"
                    else:
                        color = Color.FromArgb(0, 128, 0)
                        estado_text = "VISIBLE"
                    
                    _append_text("    └─ LINK - ", Color.Gray, False, False)
                    _append_text(placement_name, color, True, False)
                    _append_text(" [", Color.Gray, False, False)
                    _append_text(estado_text, color, True, False)
                    _append_text("]", Color.Gray, False, True)
                    
                    if info.get("workset_name"):
                        _append_text("         Workset: {0}".format(info["workset_name"]), Color.Gray, False, True)
                
                # SEGUNDO: Mostrar configuración Custom del TIPO (usando la primera instancia)
                if instances and len(instances) > 0:
                    first_instance = instances[0]["instance"]
                    try:
                        custom_settings = get_link_custom_settings(view, first_instance)
                        if custom_settings.get("mode") == "Custom":
                            log("")  # Espacio antes de la configuración custom
                            _append_text("    ⚙ CONFIGURACIÓN CUSTOM:", Color.FromArgb(100, 100, 200), True, True)
                            
                            # Mostrar cada configuración con mejor formato
                            config_items = [
                                ("Vista vinculada", custom_settings.get("linked_view", "Ninguna")),
                                ("Filtros", custom_settings.get("view_filters", "N/A")),
                                ("Rango", custom_settings.get("view_range", "N/A")),
                                ("Fase", custom_settings.get("phase", "N/A")),
                                ("Filtro fase", custom_settings.get("phase_filter", "N/A")),
                                ("Detalle", custom_settings.get("detail_level", "N/A")),
                                ("Disciplina", custom_settings.get("discipline", "N/A")),
                                ("Relleno color", custom_settings.get("color_fill", "N/A")),
                                ("Estilos", custom_settings.get("object_styles", "N/A")),
                                ("Vínculos anidados", custom_settings.get("nested_links", "N/A"))
                            ]
                            
                            for label, value in config_items:
                                if value != "N/A" and value != "Por vista anfitrión":  # No mostrar valores por defecto
                                    _append_text("      • {0}: ".format(label), Color.Gray, False, False)
                                    _append_text(value, Color.FromArgb(50, 50, 150), False, True)
                        elif custom_settings.get("mode") == "Por vista vinculada":
                            log("")  # Espacio antes del modo
                            _append_text("    ⚙ Modo: Por vista vinculada", Color.FromArgb(100, 100, 200), False, True)
                        # Si es "Por vista anfitrión" no mostramos nada (es el default)
                    except:
                        pass
                
                log("")  # Espacio entre archivos
        
        log("="*80)
        log("Fin del análisis")

    def on_view_selection_changed(self, sender, e):
        """Evento cuando cambia la selección de vistas"""
        selected_count = len(self.views_listbox.SelectedIndices)
        
        # Calcular límite dinámico basado en cantidad de vínculos
        link_count = len(self.links_data)
        if link_count <= 10:
            auto_limit = 3  # Proyecto pequeño: hasta 3 vistas auto-análisis
        elif link_count <= 20:
            auto_limit = 2  # Proyecto mediano: hasta 2 vistas
        else:
            auto_limit = 1  # Proyecto grande: solo 1 vista
        
        if selected_count > 0 and selected_count <= auto_limit:
            # Ejecutar análisis automático
            selected_views = []
            for i in self.views_listbox.SelectedIndices:
                selected_views.append(self.views_data[i])
            self.analyze_views_visibility(selected_views, None)
        elif selected_count > auto_limit:
            # Múltiples vistas - mostrar resumen
            self.analysis_box_views.Clear()
            self.analysis_box_views.AppendText("="*60 + "\n")
            self.analysis_box_views.AppendText("RESUMEN DE SELECCIÓN\n")
            self.analysis_box_views.AppendText("="*60 + "\n\n")
            self.analysis_box_views.AppendText("📋 Vistas seleccionadas: {0}\n".format(selected_count))
            self.analysis_box_views.AppendText("📁 Vínculos en proyecto: {0}\n\n".format(link_count))
            self.analysis_box_views.AppendText("→ Presiona 'Analizar Visibilidad' para ver el análisis detallado\n")
            self.analysis_box_views.AppendText("\n💡 Auto-análisis limitado a {0} vista(s) en proyectos con {1}+ vínculos\n".format(auto_limit, link_count))
            self.analysis_box_views.AppendText("="*60)
        else:
            # Ninguna vista seleccionada
            self.analysis_box_views.Clear()
            self.analysis_box_views.AppendText("Selecciona hasta {0} vista(s) para análisis automático\n".format(auto_limit))
            self.analysis_box_views.AppendText("o más vistas y presiona 'Analizar Visibilidad'")

    def on_template_selection_changed(self, sender, e):
        """Evento cuando cambia la selección de plantillas"""
        selected_count = len(self.templates_listbox.SelectedIndices)
        
        # Calcular límite dinámico basado en cantidad de tipos de vínculos
        link_type_count = len(self.link_types_data)
        if link_type_count <= 10:
            auto_limit = 3  # Pocos vínculos: hasta 3 plantillas
        elif link_type_count <= 20:
            auto_limit = 2  # Cantidad media: hasta 2 plantillas
        else:
            auto_limit = 1  # Muchos vínculos: solo 1 plantilla
        
        if selected_count > 0 and selected_count <= auto_limit:
            # Ejecutar análisis automático
            selected_templates = []
            for i in self.templates_listbox.SelectedIndices:
                selected_templates.append(self.templates_data[i])
            self.analyze_templates_visibility(selected_templates, None)
        elif selected_count > auto_limit:
            # Múltiples plantillas - mostrar resumen
            self.analysis_box_templates.Clear()
            self.analysis_box_templates.AppendText("="*60 + "\n")
            self.analysis_box_templates.AppendText("RESUMEN DE SELECCIÓN\n")
            self.analysis_box_templates.AppendText("="*60 + "\n\n")
            self.analysis_box_templates.AppendText("📋 Plantillas seleccionadas: {0}\n".format(selected_count))
            self.analysis_box_templates.AppendText("📁 Tipos de vínculos: {0}\n\n".format(link_type_count))
            self.analysis_box_templates.AppendText("→ Presiona 'Analizar Visibilidad' para ver el análisis detallado\n")
            self.analysis_box_templates.AppendText("\n💡 Auto-análisis limitado a {0} plantilla(s) en proyectos con {1}+ vínculos\n".format(auto_limit, link_type_count))
            self.analysis_box_templates.AppendText("="*60)
        else:
            # Ninguna plantilla seleccionada
            self.analysis_box_templates.Clear()
            self.analysis_box_templates.AppendText("Selecciona hasta {0} plantilla(s) para análisis automático\n".format(auto_limit))
            self.analysis_box_templates.AppendText("o más plantillas y presiona 'Analizar Visibilidad'")

    def apply_operation(self, sender, e):
        """Aplicar operación sin cerrar la ventana"""
        items1, items2, mode = self.get_selected_items()
        
        if mode == "templates":
            self.apply_template_operation(items1, items2, close_after=False)
        else:
            self.apply_view_operation(items1, items2, close_after=False)
    
    def open_custom_config(self, sender, e):
        """Abrir ventana de configuración Custom"""
        try:
            # Verificar selecciones
            selected_views = []
            for i in self.views_listbox.SelectedIndices:
                selected_views.append(self.views_data[i])
            
            if not selected_views:
                MessageBox.Show("Selecciona al menos una vista primero",
                                "Selección requerida", MessageBoxButtons.OK, MessageBoxIcon.Information)
                return
            
            # Obtener vínculos seleccionados
            selected_links = self.get_selected_link_instances()
            
            if not selected_links or len(selected_links) == 0:
                MessageBox.Show("Selecciona al menos un vínculo en el TreeView",
                                "Selección requerida", MessageBoxButtons.OK, MessageBoxIcon.Information)
                return
            
            # Convertir a lista si es necesario
            if not isinstance(selected_links, list):
                selected_links = list(selected_links)
            
            # AQUÍ EL CAMBIO IMPORTANTE: agregar is_template_mode=False
            config_form = CustomConfigForm(self.doc, selected_views, selected_links, 
                                        self.link_groups, is_template_mode=False)
            
            if config_form.ShowDialog() == DialogResult.OK:
                self.status_label.Text = "Configuración Custom aplicada"
                if len(selected_views) <= 3:
                    self.analyze_views_visibility(selected_views, None)
        
        except Exception as ex:
            MessageBox.Show("Error detallado: " + str(ex) + "\nTipo: " + str(type(selected_links)), "Error Debug")
            import traceback
            print(traceback.format_exc())

    def open_custom_config_for_templates(self, sender, e):
        """Abrir ventana de configuración Custom para plantillas"""
        try:
            # Verificar selecciones de plantillas
            selected_templates = []
            for i in self.templates_listbox.SelectedIndices:
                selected_templates.append(self.templates_data[i])
            
            if not selected_templates:
                MessageBox.Show("Selecciona al menos una plantilla primero",
                                "Selección requerida", MessageBoxButtons.OK, MessageBoxIcon.Information)
                return
            
            # Obtener tipos de vínculos seleccionados
            selected_link_types = []
            for i in range(self.link_types_listbox.Items.Count):
                if self.link_types_listbox.GetItemChecked(i):
                    selected_link_types.append(self.link_types_data[i])
            
            if not selected_link_types or len(selected_link_types) == 0:
                MessageBox.Show("Selecciona al menos un vínculo para configurar",
                                "Selección requerida", MessageBoxButtons.OK, MessageBoxIcon.Information)
                return
            
            # Convertir tipos de vínculos a instancias para reusar CustomConfigForm
            all_instances = list(DB.FilteredElementCollector(self.doc).OfClass(DB.RevitLinkInstance))
            
            selected_instances = []
            for link_type in selected_link_types:
                # Buscar la primera instancia de este tipo
                for instance in all_instances:
                    if instance.GetTypeId() == link_type.Id:
                        selected_instances.append(instance)
                        break
                else:
                    # Si no hay instancia cargada de este tipo, mostrar advertencia
                    type_name = DB.Element.Name.GetValue(link_type) if hasattr(DB.Element, 'Name') else link_type.Name
                    MessageBox.Show("El vínculo '{0}' no tiene instancias cargadas.\nNo se puede configurar.".format(type_name),
                                "Vínculo no cargado", MessageBoxButtons.OK, MessageBoxIcon.Warning)
                    return
            
            if not selected_instances:
                MessageBox.Show("No se encontraron instancias cargadas de los vínculos seleccionados",
                            "Error", MessageBoxButtons.OK, MessageBoxIcon.Warning)
                return
            
            # AQUÍ EL CAMBIO IMPORTANTE: pasar is_template_mode=True
            config_form = CustomConfigForm(self.doc, selected_templates, selected_instances, 
                                        self.link_groups, is_template_mode=True)
            config_form.Text = "Configuración de visualización para Plantillas de Vista"
            
            if config_form.ShowDialog() == DialogResult.OK:
                self.status_label.Text = "Configuración Custom aplicada a plantillas"
                # Actualizar análisis si hay pocas plantillas seleccionadas
                if len(selected_templates) <= 3:
                    self.analyze_templates_visibility(selected_templates, None)
        
        except Exception as ex:
            MessageBox.Show("Error: " + str(ex), "Error")
            import traceback
            print(traceback.format_exc())

    def reset_to_host_view(self, sender, e):
        """Restablecer vínculos seleccionados a 'Por vista de anfitrión' - VERSIÓN DIRECTA"""
        try:
            # Verificar selecciones
            selected_views = []
            for i in self.views_listbox.SelectedIndices:
                selected_views.append(self.views_data[i])
            
            if not selected_views:
                MessageBox.Show("Selecciona al menos una vista primero",
                                "Selección requerida", MessageBoxButtons.OK, MessageBoxIcon.Information)
                return
            
            # Obtener vínculos seleccionados
            selected_links = self.get_selected_link_instances()
            
            if not selected_links or len(selected_links) == 0:
                MessageBox.Show("Selecciona al menos un vínculo para restablecer",
                                "Selección requerida", MessageBoxButtons.OK, MessageBoxIcon.Information)
                return
            
            # Aplicar restablecimiento directamente
            total_successful = 0
            total_failed = 0
            
            with revit.TransactionGroup("Restablecer vínculos a vista anfitrión"):
                for view in selected_views:
                    with revit.Transaction("Restablecer en " + view.Name):
                        results = reset_links_to_host_view(view, selected_links)
                        total_successful += results["successful"]
                        total_failed += results["failed"]
            
            # Actualizar status y análisis
            self.status_label.Text = "Restablecido a vista anfitrión: {0} exitosas, {1} fallidas".format(
                total_successful, total_failed)
            
            # Actualizar análisis automáticamente si hay pocas vistas
            if len(selected_views) <= 3:
                self.analyze_views_visibility(selected_views, None)
        
        except Exception as ex:
            MessageBox.Show("Error: " + str(ex), "Error")
            import traceback
            print(traceback.format_exc())

    def reset_to_host_view_templates(self, sender, e):
        """Restablecer vínculos seleccionados a 'Por vista de anfitrión' en plantillas"""
        try:
            # Verificar selecciones de plantillas
            selected_templates = []
            for i in self.templates_listbox.SelectedIndices:
                selected_templates.append(self.templates_data[i])
            
            if not selected_templates:
                MessageBox.Show("Selecciona al menos una plantilla primero",
                                "Selección requerida", MessageBoxButtons.OK, MessageBoxIcon.Information)
                return
            
            # Obtener tipos de vínculos seleccionados
            selected_link_types = []
            for i in range(self.link_types_listbox.Items.Count):
                if self.link_types_listbox.GetItemChecked(i):
                    selected_link_types.append(self.link_types_data[i])
            
            if not selected_link_types or len(selected_link_types) == 0:
                MessageBox.Show("Selecciona al menos un tipo de vínculo para restablecer",
                                "Selección requerida", MessageBoxButtons.OK, MessageBoxIcon.Information)
                return
            
            # Aplicar restablecimiento directamente usando tipos
            from Autodesk.Revit.DB import LinkVisibility
            total_successful = 0
            total_failed = 0
            
            with revit.TransactionGroup("Restablecer vínculos a vista anfitrión en plantillas"):
                for template in selected_templates:
                    with revit.Transaction("Restablecer en plantilla " + template.Name):
                        for link_type in selected_link_types:
                            try:
                                # Trabajar directamente con el ID del tipo
                                link_type_id = link_type.Id
                                
                                # Obtener configuración actual
                                settings = template.GetLinkOverrides(link_type_id)
                                
                                # SOLO establecer el tipo principal a ByHostView
                                settings.LinkVisibilityType = LinkVisibility.ByHostView
                                
                                # Aplicar - esto restablece TODO automáticamente
                                template.SetLinkOverrides(link_type_id, settings)
                                total_successful += 1
                                
                            except Exception as ex:
                                total_failed += 1
                                print("Error restableciendo tipo {0}: {1}".format(link_type_id, str(ex)))
            
            # Actualizar status
            self.status_label.Text = "Restablecido a vista anfitrión: {0} exitosas, {1} fallidas".format(
                total_successful, total_failed)
            
            # Actualizar análisis automáticamente si hay pocas plantillas
            if len(selected_templates) <= 3:
                self.analyze_templates_visibility(selected_templates, None)
        
        except Exception as ex:
            MessageBox.Show("Error: " + str(ex), "Error")
            import traceback
            print(traceback.format_exc())

    def apply_view_operation(self, selected_views, selected_links, close_after=False):
        """Aplicar operacion en vistas - versión simplificada"""
        if not selected_views:
            MessageBox.Show("Selecciona al menos una vista", "Error",
                            MessageBoxButtons.OK, MessageBoxIcon.Warning)
            return
        
        if close_after:
            message = "¿Aplicar cambios en VISTAS?\n\n"
            message += "Vistas: {0}\n".format(len(selected_views))
            message += "Emplazamientos visibles: {0}\n".format(len(selected_links))
            message += "\nLos emplazamientos NO seleccionados serán OCULTADOS"
            
            result = MessageBox.Show(message, "Confirmar Operación",
                                    MessageBoxButtons.YesNo, MessageBoxIcon.Question)
            if result != DialogResult.Yes:
                return
        
        self.perform_view_operation(selected_views, selected_links, close_after)
    
    def apply_template_operation(self, selected_templates, selected_link_types, close_after=False):
        """Aplicar operacion en plantillas (sin Principal/emplazamiento/Ambos, sin Aislar)"""
        if not selected_templates:
            MessageBox.Show("Selecciona al menos una plantilla", "Error",
                            MessageBoxButtons.OK, MessageBoxIcon.Warning)
            return

        if close_after:
            message = "¿Aplicar cambios en PLANTILLAS?\n\n"
            message += "Plantillas: {0}\n".format(len(selected_templates))
            message += "Vinculos visibles: {0}\n".format(len(selected_link_types))
            message += "\n⚠ Los vinculos NO seleccionados seran OCULTADOS"
            result = MessageBox.Show(message, "Confirmar Operacion en Plantillas",
                                    MessageBoxButtons.YesNo, MessageBoxIcon.Question)
            if result != DialogResult.Yes:
                return

        self.perform_template_operation(selected_templates, selected_link_types, close_after)
    
    def perform_view_operation(self, views, selected_links, close_after=True):
        """Ejecutar operacion en vistas - versión simplificada"""
        successful = 0
        failed = 0
        skipped = 0

        transaction_name = "Control de emplazamientos en vistas"
        invalid = DB.ElementId.InvalidElementId

        with revit.Transaction(transaction_name):
            # Todos los vínculos del proyecto
            all_links = list(DB.FilteredElementCollector(self.doc).OfClass(DB.RevitLinkInstance))
            all_link_types = list(DB.FilteredElementCollector(self.doc).OfClass(DB.RevitLinkType).ToElements())

            # Conjunto de IDs seleccionados
            selected_ids = {link.Id for link in selected_links} if selected_links else set()

            for view in views:
                # Omitir vistas que usan plantilla
                try:
                    if view.ViewTemplateId != invalid:
                        skipped += 1
                        continue
                except:
                    skipped += 1
                    continue

                # Primero: controlar los TIPOS principales
                # Si hay emplazamientos seleccionados, asegurar que su tipo esté visible
                selected_type_ids = set()
                for link in selected_links:
                    selected_type_ids.add(link.GetTypeId())
                
                for link_type in all_link_types:
                    try:
                        if link_type.Id in selected_type_ids:
                            # Mostrar tipos que tienen emplazamientos seleccionados
                            result = control_link_type_visibility(view, link_type, action="show")
                        else:
                            # Ocultar tipos sin emplazamientos seleccionados
                            result = control_link_type_visibility(view, link_type, action="hide")
                        
                        if "error" not in result:
                            successful += 1
                        else:
                            failed += 1
                    except:
                        failed += 1

                # Segundo: controlar las INSTANCIAS (emplazamientos)
                for link in all_links:
                    try:
                        if link.Id in selected_ids:
                            # Mostrar los emplazamientos seleccionados
                            result = control_link_visibility(view, link, action="show")
                        else:
                            # Ocultar los emplazamientos no seleccionados
                            result = control_link_visibility(view, link, action="hide")
                        
                        if "error" not in result:
                            successful += 1
                        else:
                            failed += 1
                    except:
                        failed += 1

        self.status_label.Text = "Operaciones: {0} exitosas, {1} fallidas | {2} vistas con plantilla omitidas".format(
            successful, failed, skipped)

        if close_after:
            self.DialogResult = DialogResult.OK
            self.Close()
        else:
            # Guardar selecciones y estado de expansión antes de recargar
            selected_nodes = {}
            expanded_nodes = []
            for file_node in self.links_treeview.Nodes:
                if file_node.IsExpanded:
                    expanded_nodes.append(file_node.Text)
                for child_node in file_node.Nodes:
                    if child_node.Tag:
                        selected_nodes[child_node.Tag.Id] = child_node.Checked
            
            # Recargar para mostrar nuevo estado
            self.load_links_with_placements()
            
            # Restaurar selecciones y estado de expansión
            for file_node in self.links_treeview.Nodes:
                # Restaurar expansión
                if file_node.Text in expanded_nodes:
                    file_node.Expand()
                # Restaurar selecciones
                for child_node in file_node.Nodes:
                    if child_node.Tag and child_node.Tag.Id in selected_nodes:
                        child_node.Checked = selected_nodes[child_node.Tag.Id]
            
            # Ejecutar análisis automáticamente después de aplicar
            selected_views_for_analysis = []
            for i in self.views_listbox.SelectedIndices:
                selected_views_for_analysis.append(self.views_data[i])
            
            if selected_views_for_analysis:
                self.analyze_views_visibility(selected_views_for_analysis, None)

    def perform_template_operation(self, templates, visible_link_types, close_after=True):
        """Ejecutar operacion en plantillas (mostrar seleccionados / ocultar resto)"""
        successful = 0
        failed = 0

        # Todos los tipos de vínculo
        all_link_types = list(self.link_types_data)

        # Conjunto de visibles (seleccionados)
        visibles = {lt.Id for lt in visible_link_types}

        with revit.TransactionGroup("Actualizar visibilidad en plantillas"):
            for plantilla in templates:
                with revit.Transaction("Modificar plantilla: " + plantilla.Name):
                    categoria_vinculo = DB.Category.GetCategory(self.doc, DB.BuiltInCategory.OST_RvtLinks)
                    # Asegurar categoría visible
                    if plantilla.GetCategoryHidden(categoria_vinculo.Id):
                        plantilla.SetCategoryHidden(categoria_vinculo.Id, False)

                    for link_type in all_link_types:
                        try:
                            eids = List[DB.ElementId]()
                            eids.Add(link_type.Id)
                            if link_type.Id in visibles:
                                plantilla.UnhideElements(eids)
                            else:
                                plantilla.HideElements(eids)
                            successful += 1
                        except:
                            failed += 1

        self.status_label.Text = "Plantillas: {0} operaciones exitosas, {1} fallidas".format(successful, failed)

        if close_after:
            self.show_template_results(templates, visible_link_types, successful, failed)
            self.DialogResult = DialogResult.OK
            self.Close()
        else:
            # Ejecutar análisis automáticamente después de aplicar
            selected_templates_for_analysis = []
            for i in self.templates_listbox.SelectedIndices:
                selected_templates_for_analysis.append(self.templates_data[i])
            
            # Ejecutar el análisis de plantillas
            if selected_templates_for_analysis:
                self.analyze_templates_visibility(selected_templates_for_analysis, None)
            
            self.status_label.Text = "Plantillas: {0} operaciones exitosas, {1} fallidas".format(successful, failed)
    
    def show_template_results(self, templates, visible_links, successful, failed):
        """Mostrar resultados para plantillas"""
        print("="*70)
        print("RESULTADOS DE OPERACIÓN EN PLANTILLAS")
        print("="*70)
        print("Plantillas modificadas: {0}".format(len(templates)))
        print("Vínculos configurados como visibles: {0}".format(len(visible_links)))
        print("Operaciones exitosas: {0}".format(successful))
        print("Operaciones fallidas: {0}".format(failed))
        print("-"*70)
        
        print("\nPlantillas modificadas:")
        for template in templates[:10]:
            print("  • " + template.Name)
        if len(templates) > 10:
            print("  ... y {0} más".format(len(templates) - 10))
        
        print("\nVínculos visibles:")
        for link in visible_links[:10]:
            nombre = DB.Element.Name.GetValue(link) if hasattr(DB.Element, 'Name') else link.Name
            print("  🟢 " + nombre)
        if len(visible_links) > 10:
            print("  ... y {0} más".format(len(visible_links) - 10))
        
        print("\n" + "="*70)
        print("PLANTILLAS ACTUALIZADAS")
        print("Las vistas que usen estas plantillas reflejarán los cambios")
        print("="*70)
    
    def analyze_unused_templates(self, sender, e):
        """Identificar plantillas que no están siendo usadas"""
        unused_templates = []
        all_views = DB.FilteredElementCollector(self.doc).OfClass(DB.View).ToElements()
        
        for template in self.templates_data:
            is_used = False
            for view in all_views:
                if not view.IsTemplate and view.ViewTemplateId == template.Id:
                    is_used = True
                    break
            if not is_used:
                unused_templates.append(template)
        
        # Mostrar resultado en el panel de análisis
        self.analysis_box_templates.Clear()
        self.analysis_box_templates.AppendText("="*70 + "\n")
        self.analysis_box_templates.AppendText("PLANTILLAS SIN USO\n")
        self.analysis_box_templates.AppendText("="*70 + "\n\n")
        
        if unused_templates:
            self.analysis_box_templates.AppendText("Se encontraron {0} plantillas sin uso:\n\n".format(len(unused_templates)))
            for template in unused_templates:
                self.analysis_box_templates.AppendText("  - " + template.Name + "\n")
            self.analysis_box_templates.AppendText("\n")
            self.analysis_box_templates.AppendText("Usa el botón 'limpiar sin uso' para eliminarlas\n")
        else:
            self.analysis_box_templates.AppendText("Todas las plantillas están siendo utilizadas\n")
        
        self.analysis_box_templates.AppendText("\n" + "="*70)
        self.status_label.Text = "{0} plantillas sin uso encontradas".format(len(unused_templates))

    def purge_unused_templates(self, sender, e):
        """Eliminar plantillas no utilizadas"""
        # Primero identificar las no usadas
        unused_templates = []
        all_views = DB.FilteredElementCollector(self.doc).OfClass(DB.View).ToElements()
        
        for template in self.templates_data:
            is_used = False
            for view in all_views:
                if not view.IsTemplate and view.ViewTemplateId == template.Id:
                    is_used = True
                    break
            if not is_used:
                unused_templates.append(template)
        
        if not unused_templates:
            MessageBox.Show("No hay plantillas sin uso para limpiar", "Información",
                        MessageBoxButtons.OK, MessageBoxIcon.Information)
            return
        
        # Confirmar antes de eliminar
        message = "¿Eliminar {0} plantillas sin uso?\n\n".format(len(unused_templates))
        message += "Plantillas a eliminar:\n"
        for t in unused_templates[:10]:
            message += "• " + t.Name + "\n"
        if len(unused_templates) > 10:
            message += "... y {0} más".format(len(unused_templates) - 10)
        
        result = MessageBox.Show(message, "Confirmar eliminación",
                            MessageBoxButtons.YesNo, MessageBoxIcon.Warning)
        
        if result == DialogResult.Yes:
            deleted = 0
            failed = 0
            with revit.Transaction("limpiar plantillas sin uso"):
                for template in unused_templates:
                    try:
                        self.doc.Delete(template.Id)
                        deleted += 1
                    except:
                        failed += 1
            
            if failed > 0:
                MessageBox.Show("Se eliminaron {0} plantillas\n{1} no se pudieron eliminar".format(deleted, failed), 
                            "Completado", MessageBoxButtons.OK, MessageBoxIcon.Information)
            else:
                MessageBox.Show("Se eliminaron {0} plantillas correctamente".format(deleted), 
                            "Completado", MessageBoxButtons.OK, MessageBoxIcon.Information)
            
            # Recargar lista
            self.load_templates()
            self.status_label.Text = "Plantillas purgadas: {0} eliminadas".format(deleted)

    def generate_template_report(self, sender, e):
        """Generar reporte completo de uso de plantillas"""
        self.analysis_box_templates.Clear()
        
        def _append_text(text, color=None, bold=False, newline=True):
            try:
                rtb = self.analysis_box_templates
                rtb.SelectionStart = rtb.TextLength
                rtb.SelectionLength = 0
                rtb.SelectionColor = color if color else Color.Black
                rtb.SelectionFont = Font(rtb.Font, FontStyle.Bold if bold else FontStyle.Regular)
                rtb.AppendText(text + ("\r\n" if newline else ""))
                rtb.SelectionColor = Color.Black
                rtb.SelectionFont = Font(rtb.Font, FontStyle.Regular)
                rtb.ScrollToCaret()
            except:
                pass
        
        def log(line):
            _append_text(line, None, False, True)
        
        log("="*70)
        log("REPORTE DE USO DE PLANTILLAS")
        log("="*70)
        log("")
        
        all_views = list(DB.FilteredElementCollector(self.doc).OfClass(DB.View).ToElements())
        views_without_template = []
        template_usage = {}
        
        for view in all_views:
            if view.IsTemplate:
                continue
                
            if view.ViewTemplateId == DB.ElementId.InvalidElementId:
                views_without_template.append(view)
            else:
                template_id = view.ViewTemplateId
                if template_id not in template_usage:
                    template_usage[template_id] = []
                template_usage[template_id].append(view.Name)
        
        used_templates = []
        unused_templates = []
        total_views_with_template = 0
        
        for template in self.templates_data:
            if template.Id in template_usage:
                used_templates.append((template, template_usage[template.Id]))
                total_views_with_template += len(template_usage[template.Id])
            else:
                unused_templates.append(template)
        
        used_templates.sort(key=lambda x: len(x[1]), reverse=True)
        
        for template, view_names in used_templates:
            _append_text("PLANTILLA: ", None, True, False)
            _append_text(template.Name, Color.FromArgb(0, 0, 150), True, True)
            _append_text("Usada en ", Color.Gray, False, False)
            _append_text(str(len(view_names)), Color.FromArgb(0, 128, 0), True, False)
            _append_text(" vista(s):", Color.Gray, False, True)
            
            for view_name in sorted(view_names)[:50]:
                _append_text("  • ", Color.Gray, False, False)
                _append_text(view_name, None, False, True)
            if len(view_names) > 50:
                _append_text("  ... y {0} más".format(len(view_names) - 50), Color.Gray, False, True)
            
            log("-"*50)
            log("")
        
        log("="*70)
        _append_text("RESUMEN:", None, True, True)
        _append_text("• Plantillas en uso: ", None, False, False)
        _append_text(str(len(used_templates)), Color.FromArgb(0, 128, 0), True, True)
        
        if unused_templates:
            _append_text("• Plantillas sin uso: ", None, False, False)
            _append_text(str(len(unused_templates)), Color.FromArgb(200, 0, 0), True, False)
            _append_text(" (usa 'Plantillas sin uso' para ver detalles)", Color.Gray, False, True)
        
        _append_text("• Total de vistas con plantilla: ", None, False, False)
        _append_text(str(total_views_with_template), Color.FromArgb(0, 0, 150), True, True)
        
        _append_text("• Vistas sin plantilla: ", None, False, False)
        _append_text(str(len(views_without_template)), Color.FromArgb(150, 100, 0), True, True)
        log("="*70)
        
        self.status_label.Text = "Reporte generado: {0} plantillas en uso".format(len(used_templates))

    def cancel_operation(self, sender, e):
        """Cancelar operación"""
        self.DialogResult = DialogResult.Cancel
        self.Close()

# =============================================================================
# FUNCIÓN PRINCIPAL
# =============================================================================

def main():
    """Función principal - abre directamente el panel de gestión avanzada"""
    try:
        # Verificar vínculos
        link_instances = list(DB.FilteredElementCollector(revit.doc).OfClass(DB.RevitLinkInstance))
        link_types = list(DB.FilteredElementCollector(revit.doc).OfClass(DB.RevitLinkType))
        
        if not link_instances and not link_types:
            forms.alert("No se encontraron vinculos de Revit en este proyecto", title="Sin vinculos")
            return
        
        # Abrir directamente el formulario de gestión avanzada
        form = AdvancedLinkControlForm()
        form.ShowDialog()
    
    except Exception as e:
        forms.alert("Error: " + str(e), title="Error")
        import traceback
        print(traceback.format_exc())

# SCRIPT PRINCIPAL
if __name__ == "__main__":
    main()
