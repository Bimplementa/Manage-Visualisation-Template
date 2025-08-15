# encoding: utf-8
"""
CONTROL AVANZADO DE VISIBILIDAD DE VÍNCULOS
Script con gestión completa para vistas y plantillas de vista
Permite controlar la visibilidad de vínculos tanto en vistas normales como en plantillas
"""

from pyrevit import revit, DB, forms, script
from System.Collections.Generic import List
import clr
clr.AddReference('System.Windows.Forms')
clr.AddReference('System.Drawing')

from System.Windows.Forms import (
    Form, Button, Label, ListBox, ComboBox, TextBox, Panel,
    SelectionMode, DialogResult, MessageBox, MessageBoxButtons,
    MessageBoxIcon, FormBorderStyle, FormStartPosition,
    ComboBoxStyle, CheckBox, RadioButton, GroupBox, Keys,
    ToolTip, PictureBox, FlatStyle, TabControl, TabPage,
    RichTextBox
)
from System.Drawing import Size, Point, Font, FontStyle, Color, ContentAlignment

# =============================================================================
# FUNCIONES CORE REUTILIZABLES
# =============================================================================

def control_link_visibility(view, link, mode="main", action="toggle"):
    """
    Función principal para controlar visibilidad
    mode: "main" (principal), "workset", "both"
    action: "hide", "show", "toggle"
    """
    doc = revit.doc
    results = {"main": None, "workset": None}
    
    try:
        if mode in ["main", "both"]:
            # Control de casilla principal
            target_id = link.GetTypeId() if hasattr(link, 'GetTypeId') else link.Id
            target_element = doc.GetElement(target_id)
            
            element_ids = List[DB.ElementId]()
            element_ids.Add(target_id)
            
            if action == "toggle":
                is_hidden = target_element.IsHidden(view) if target_element else False
                if is_hidden:
                    view.UnhideElements(element_ids)
                    results["main"] = "shown"
                else:
                    view.HideElements(element_ids)
                    results["main"] = "hidden"
            elif action == "hide":
                view.HideElements(element_ids)
                results["main"] = "hidden"
            else:  # show
                view.UnhideElements(element_ids)
                results["main"] = "shown"
        
        if mode in ["workset", "both"] and hasattr(link, 'IsHidden'):
            # Control de workset (solo para instancias, no para tipos)
            element_ids = List[DB.ElementId]()
            element_ids.Add(link.Id)
            
            if action == "toggle":
                is_hidden = link.IsHidden(view)
                if is_hidden:
                    view.UnhideElements(element_ids)
                    results["workset"] = "shown"
                else:
                    view.HideElements(element_ids)
                    results["workset"] = "hidden"
            elif action == "hide":
                view.HideElements(element_ids)
                results["workset"] = "hidden"
            else:  # show
                view.UnhideElements(element_ids)
                results["workset"] = "shown"
    
    except Exception as ex:
        return {"error": str(ex)}
    
    return results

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
        "workset_hidden": False,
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
        
        # Estado del workset (solo para instancias)
        if hasattr(link, 'IsHidden'):
            status["workset_hidden"] = link.IsHidden(view)
        
        # Determinar estado general
        if status["category_hidden"] or status["main_hidden"]:
            status["overall_status"] = "hidden"
        elif status["workset_hidden"]:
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
        
        self.setup_form()
        self.load_data()
        self.setup_tooltips()
    
    def setup_form(self):
        """Configurar la interfaz con tabs para vistas y plantillas"""
        self.Text = "Gestión Avanzada de Visualización de Vínculos"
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
        title_label.Text = "Gestión Avanzada de Visualización de Vínculos - Vistas y Plantillas"
        title_label.Font = Font("Arial", 13, FontStyle.Bold)
        title_label.Location = Point(20, 15)
        title_label.Size = Size(1000, 30)
        title_panel.Controls.Add(title_label)
        
        # Tab Control principal
        self.tab_control = TabControl()
        self.tab_control.Location = Point(10, 55)
        self.tab_control.Size = Size(1160, 1200)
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
        # ---- 6) Resultado del Análisis (Plantillas) ----
        self.templates_tab.AutoScroll = True

        analysis_group_tpl = GroupBox()
        analysis_group_tpl.Text = "6. Resultado del Analisis"
        analysis_group_tpl.Location = Point(15, 600)
        analysis_group_tpl.Size = Size(1115, 535)
        self.templates_tab.Controls.Add(analysis_group_tpl)

        self.analysis_box_templates = RichTextBox()
        self.analysis_box_templates.Location = Point(10, 20)
        self.analysis_box_templates.Size = Size(1090, 500)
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
        
        # Botones principales (compartidos entre tabs)
        apply_btn = Button()
        apply_btn.Text = "APLICAR"
        apply_btn.Location = Point(670, 1280)
        apply_btn.Size = Size(100, 35)
        apply_btn.Font = Font("Arial", 9, FontStyle.Bold)
        apply_btn.BackColor = Color.FromArgb(0, 122, 204)
        apply_btn.ForeColor = Color.White
        apply_btn.FlatStyle = FlatStyle.Flat
        apply_btn.Click += self.apply_operation
        self.Controls.Add(apply_btn)
        
        execute_btn = Button()
        execute_btn.Text = "APLICAR Y CERRAR"
        execute_btn.Location = Point(780, 1280)
        execute_btn.Size = Size(140, 35)
        execute_btn.Font = Font("Arial", 9, FontStyle.Bold)
        execute_btn.BackColor = Color.FromArgb(40, 167, 69)
        execute_btn.ForeColor = Color.White
        execute_btn.FlatStyle = FlatStyle.Flat
        execute_btn.Click += self.execute_operation
        self.Controls.Add(execute_btn)
        
        cancel_btn = Button()
        cancel_btn.Text = "Cerrar"
        cancel_btn.Location = Point(930, 1280)
        cancel_btn.Size = Size(90, 35)
        cancel_btn.Click += self.cancel_operation
        self.Controls.Add(cancel_btn)
        
        # Label de estado
        self.status_label = Label()
        self.status_label.Text = "Listo"
        self.status_label.Location = Point(15, 1290)
        self.status_label.Size = Size(500, 20)
        self.status_label.ForeColor = Color.FromArgb(100, 100, 100)
        self.Controls.Add(self.status_label)
    
    def setup_views_tab(self):
        """Configurar tab de vistas (funcionalidad original)"""
        # Grupo de Vistas
        views_group = GroupBox()
        views_group.Text = "1. Seleccionar Vistas"
        views_group.Location = Point(15, 20)
        views_group.Size = Size(550, 340)
        self.views_tab.Controls.Add(views_group)
        
        self.views_listbox = ListBox()
        self.views_listbox.Location = Point(10, 20)
        self.views_listbox.Size = Size(450, 280)
        self.views_listbox.SelectionMode = SelectionMode.MultiExtended
        views_group.Controls.Add(self.views_listbox)
        
        select_all_views_btn = Button()
        select_all_views_btn.Text = "Todas"
        select_all_views_btn.Font = Font("Arial", 8)
        select_all_views_btn.Location = Point(470, 20)
        select_all_views_btn.Size = Size(70, 25)
        select_all_views_btn.Click += self.select_all_views
        views_group.Controls.Add(select_all_views_btn)
        
        clear_views_btn = Button()
        clear_views_btn.Text = "Ninguna"
        clear_views_btn.Font = Font("Arial", 8)
        clear_views_btn.Location = Point(470, 50)
        clear_views_btn.Size = Size(70, 25)
        clear_views_btn.Click += self.clear_views_selection
        views_group.Controls.Add(clear_views_btn)

                # Incluir Secciones
        self.include_sections_checkbox = CheckBox()
        self.include_sections_checkbox.Text = "Incluir secciones"
        self.include_sections_checkbox.Location = Point(160, 305)
        self.include_sections_checkbox.Size = Size(140, 20)
        self.include_sections_checkbox.CheckedChanged += self.reload_views
        views_group.Controls.Add(self.include_sections_checkbox)

        # Incluir Elevaciones
        self.include_elevations_checkbox = CheckBox()
        self.include_elevations_checkbox.Text = "Incluir elevaciones"
        self.include_elevations_checkbox.Location = Point(310, 305)
        self.include_elevations_checkbox.Size = Size(150, 20)
        self.include_elevations_checkbox.CheckedChanged += self.reload_views
        views_group.Controls.Add(self.include_elevations_checkbox)
        
        self.include_3d_checkbox = CheckBox()
        self.include_3d_checkbox.Text = "Incluir vistas 3D"
        self.include_3d_checkbox.Location = Point(10, 305)
        self.include_3d_checkbox.Size = Size(150, 20)
        self.include_3d_checkbox.CheckedChanged += self.reload_views
        views_group.Controls.Add(self.include_3d_checkbox)
        
        # Grupo de Vínculos (para vistas)
        links_group = GroupBox()
        links_group.Text = "2. Seleccionar Vínculos (🟢 Visible | 🟡 Parcial | 🔴 Oculto)"
        links_group.Location = Point(580, 20)
        links_group.Size = Size(550, 340)
        self.views_tab.Controls.Add(links_group)
        
        self.links_listbox = ListBox()
        self.links_listbox.Location = Point(10, 20)
        self.links_listbox.Size = Size(450, 280)
        self.links_listbox.SelectionMode = SelectionMode.MultiExtended
        links_group.Controls.Add(self.links_listbox)
        
        select_all_links_btn = Button()
        select_all_links_btn.Text = "Todos"
        select_all_links_btn.Font = Font("Arial", 8)
        select_all_links_btn.Location = Point(470, 20)
        select_all_links_btn.Size = Size(70, 25)
        select_all_links_btn.Click += self.select_all_links
        links_group.Controls.Add(select_all_links_btn)
        
        clear_links_btn = Button()
        clear_links_btn.Text = "Ninguno"
        clear_links_btn.Font = Font("Arial", 8)
        clear_links_btn.Location = Point(470, 50)
        clear_links_btn.Size = Size(70, 25)
        clear_links_btn.Click += self.clear_links_selection
        links_group.Controls.Add(clear_links_btn)
        
        # Grupo de Filtros
        filter_group = GroupBox()
        filter_group.Text = "3. Filtros por Nombre"
        filter_group.Location = Point(15, 390)
        filter_group.Size = Size(550, 100)
        self.views_tab.Controls.Add(filter_group)
        
        filter_label = Label()
        filter_label.Text = "Búsqueda:"
        filter_label.Location = Point(10, 25)
        filter_label.Size = Size(80, 20)
        filter_group.Controls.Add(filter_label)
        
        self.filter_textbox = TextBox()
        self.filter_textbox.Location = Point(95, 23)
        self.filter_textbox.Size = Size(350, 25)
        filter_group.Controls.Add(self.filter_textbox)
        
        apply_filter_btn = Button()
        apply_filter_btn.Text = "Aplicar"
        apply_filter_btn.Location = Point(455, 22)
        apply_filter_btn.Size = Size(85, 25)
        apply_filter_btn.Click += self.apply_filter
        filter_group.Controls.Add(apply_filter_btn)
        
        self.filter_include_radio = RadioButton()
        self.filter_include_radio.Text = "Incluir coincidentes"
        self.filter_include_radio.Location = Point(10, 55)
        self.filter_include_radio.Size = Size(170, 20)
        self.filter_include_radio.Checked = True
        filter_group.Controls.Add(self.filter_include_radio)
        
        self.filter_exclude_radio = RadioButton()
        self.filter_exclude_radio.Text = "Excluir coincidentes"
        self.filter_exclude_radio.Location = Point(10, 75)
        self.filter_exclude_radio.Size = Size(170, 20)
        filter_group.Controls.Add(self.filter_exclude_radio)
        
        # Grupo de Operaciones
        operation_group = GroupBox()
        operation_group.Text = "4. Operación"
        operation_group.Location = Point(580, 390)
        operation_group.Size = Size(550, 100)
        self.views_tab.Controls.Add(operation_group)
        
        self.control_main_radio = RadioButton()
        self.control_main_radio.Text = "Principal"
        self.control_main_radio.Location = Point(10, 20)
        self.control_main_radio.Size = Size(100, 20)
        self.control_main_radio.Checked = True
        operation_group.Controls.Add(self.control_main_radio)
        
        self.control_workset_radio = RadioButton()
        self.control_workset_radio.Text = "Worksets"
        self.control_workset_radio.Location = Point(120, 20)
        self.control_workset_radio.Size = Size(100, 20)
        operation_group.Controls.Add(self.control_workset_radio)
        
        self.control_both_radio = RadioButton()
        self.control_both_radio.Text = "Ambos"
        self.control_both_radio.Location = Point(230, 20)
        self.control_both_radio.Size = Size(110, 20)
        operation_group.Controls.Add(self.control_both_radio)
        
        self.action_combo = ComboBox()
        self.action_combo.Location = Point(10, 50)
        self.action_combo.Size = Size(440, 25)
        self.action_combo.DropDownStyle = ComboBoxStyle.DropDownList
        self.action_combo.Items.Add("Ocultar")
        self.action_combo.Items.Add("Mostrar")
        self.action_combo.Items.Add("Alternar (Toggle)")
        self.action_combo.SelectedIndex = 0
        operation_group.Controls.Add(self.action_combo)
        
        self.isolate_checkbox = CheckBox()
        self.isolate_checkbox.Text = "Aislar"
        self.isolate_checkbox.Location = Point(470, 52)
        self.isolate_checkbox.Size = Size(70, 20)
        operation_group.Controls.Add(self.isolate_checkbox)
        
        # Herramientas rápidas
        quick_group = GroupBox()
        quick_group.Text = "5. Herramientas Rápidas"
        quick_group.Location = Point(15, 520)
        quick_group.Size = Size(1115, 80)
        self.views_tab.Controls.Add(quick_group)
        
        quick_reset_btn = Button()
        quick_reset_btn.Text = "⮲ Reset Vista Activa"
        quick_reset_btn.Location = Point(10, 25)
        quick_reset_btn.Size = Size(200, 40)
        quick_reset_btn.Click += self.quick_reset
        quick_group.Controls.Add(quick_reset_btn)
        
        copy_settings_btn = Button()
        copy_settings_btn.Text = "⌸ Copiar Configuración"
        copy_settings_btn.Location = Point(230, 25)
        copy_settings_btn.Size = Size(200, 40)
        copy_settings_btn.Click += self.copy_settings
        quick_group.Controls.Add(copy_settings_btn)
        
        analyze_btn = Button()
        analyze_btn.Text = "📊 Analizar Visibilidad"
        analyze_btn.Location = Point(450, 25)
        analyze_btn.Size = Size(200, 40)
        analyze_btn.Click += self.analyze_visibility
        quick_group.Controls.Add(analyze_btn)

        # 6. Resultado del Analisis (panel)

        analysis_group = GroupBox()
        analysis_group.Text = "6. Resultado del Analisis"
        analysis_group.Location = Point(15, 615)          # tus coords actuales
        analysis_group.Size = Size(1115, 535)             # tu tamaño actual
        self.views_tab.Controls.Add(analysis_group)
        # --- reemplaza TextBox() por RichTextBox() ---
        self.analysis_box_views = RichTextBox()
        self.analysis_box_views.Location = Point(10, 20)
        self.analysis_box_views.Size = Size(1090, 500)
        self.analysis_box_views.ReadOnly = True
        self.analysis_box_views.BackColor = Color.White
        self.analysis_box_views.WordWrap = False
        self.analysis_box_views.DetectUrls = False
        self.analysis_box_views.AcceptsTab = False
        self.analysis_box_views.Font = Font("Consolas", 8.5, FontStyle.Regular)
        # barras de scroll
        import System
        self.analysis_box_views.ScrollBars = System.Windows.Forms.RichTextBoxScrollBars.Both

        analysis_group.Controls.Add(self.analysis_box_views)
    
    def setup_templates_tab(self):
        """Configurar tab de plantillas de vista"""
        # Grupo de Plantillas
        templates_group = GroupBox()
        templates_group.Text = "1. Seleccionar Plantillas de Vista"
        templates_group.Location = Point(15, 20)
        templates_group.Size = Size(550, 340)
        self.templates_tab.Controls.Add(templates_group)
        
        self.templates_listbox = ListBox()
        self.templates_listbox.Location = Point(10, 20)
        self.templates_listbox.Size = Size(450, 280)
        self.templates_listbox.SelectionMode = SelectionMode.MultiExtended
        templates_group.Controls.Add(self.templates_listbox)
        
        select_all_templates_btn = Button()
        select_all_templates_btn.Text = "Todas"
        select_all_templates_btn.Font = Font("Arial", 8)
        select_all_templates_btn.Location = Point(470, 20)
        select_all_templates_btn.Size = Size(70, 25)
        select_all_templates_btn.Click += self.select_all_templates
        templates_group.Controls.Add(select_all_templates_btn)
        
        clear_templates_btn = Button()
        clear_templates_btn.Text = "Ninguna"
        clear_templates_btn.Font = Font("Arial", 8)
        clear_templates_btn.Location = Point(470, 50)
        clear_templates_btn.Size = Size(70, 25)
        clear_templates_btn.Click += self.clear_templates_selection
        templates_group.Controls.Add(clear_templates_btn)
        
        refresh_templates_btn = Button()
        refresh_templates_btn.Text = "↻ Actualizar"
        refresh_templates_btn.Font = Font("Arial", 8)
        refresh_templates_btn.Location = Point(470, 80)
        refresh_templates_btn.Size = Size(70, 25)
        refresh_templates_btn.Click += self.refresh_templates
        templates_group.Controls.Add(refresh_templates_btn)
        
        # Contador de plantillas
        self.templates_count_label = Label()
        self.templates_count_label.Text = "0 plantillas disponibles"
        self.templates_count_label.Location = Point(10, 305)
        self.templates_count_label.Size = Size(200, 20)
        self.templates_count_label.ForeColor = Color.Gray
        templates_group.Controls.Add(self.templates_count_label)
        
        # Grupo de Tipos de Vínculos (para plantillas)
        link_types_group = GroupBox()
        link_types_group.Text = "2. Seleccionar Vínculos a Mantener VISIBLES"
        link_types_group.Location = Point(580, 20)
        link_types_group.Size = Size(550, 340)
        self.templates_tab.Controls.Add(link_types_group)
        
        self.link_types_listbox = ListBox()
        self.link_types_listbox.Location = Point(10, 20)
        self.link_types_listbox.Size = Size(450, 280)
        self.link_types_listbox.SelectionMode = SelectionMode.MultiExtended
        link_types_group.Controls.Add(self.link_types_listbox)
        
        select_all_types_btn = Button()
        select_all_types_btn.Text = "Todos"
        select_all_types_btn.Font = Font("Arial", 8)
        select_all_types_btn.Location = Point(470, 20)
        select_all_types_btn.Size = Size(70, 25)
        select_all_types_btn.Click += self.select_all_link_types
        link_types_group.Controls.Add(select_all_types_btn)
        
        clear_types_btn = Button()
        clear_types_btn.Text = "Ninguno"
        clear_types_btn.Font = Font("Arial", 8)
        clear_types_btn.Location = Point(470, 50)
        clear_types_btn.Size = Size(70, 25)
        clear_types_btn.Click += self.clear_link_types_selection
        link_types_group.Controls.Add(clear_types_btn)
        
        # Info label
        info_label = Label()
        info_label.Text = "⚠ Los vínculos NO seleccionados serán OCULTADOS"
        info_label.Location = Point(10, 305)
        info_label.Size = Size(400, 20)
        info_label.ForeColor = Color.FromArgb(200, 100, 0)
        link_types_group.Controls.Add(info_label)
        
        # Grupo de Opciones para Plantillas - Simplificado
        template_options_group = GroupBox()
        template_options_group.Text = "3. Control de Visibilidad"
        template_options_group.Location = Point(15, 390)
        template_options_group.Size = Size(1115, 200)
        # Botón Analizar (Plantillas)
        analyze_tpl_btn = Button()
        analyze_tpl_btn.Text = "📊 Analizar Visibilidad"
        analyze_tpl_btn.Size = Size(180, 30)
        analyze_tpl_btn.Location = Point(1115 - 10 - 180, 20)  # derecha del grupo
        analyze_tpl_btn.Click += self.analyze_visibility
        template_options_group.Controls.Add(analyze_tpl_btn)
        self.templates_tab.Controls.Add(template_options_group)
        
        # Tipo de control (igual que en vistas)
        self.template_control_main_radio = RadioButton()
        self.template_control_main_radio.Text = "Principal"
        self.template_control_main_radio.Location = Point(10, 25)
        self.template_control_main_radio.Size = Size(100, 20)
        self.template_control_main_radio.Checked = True
        template_options_group.Controls.Add(self.template_control_main_radio)
        
        self.template_control_workset_radio = RadioButton()
        self.template_control_workset_radio.Text = "Worksets"
        self.template_control_workset_radio.Location = Point(120, 25)
        self.template_control_workset_radio.Size = Size(100, 20)
        template_options_group.Controls.Add(self.template_control_workset_radio)
        
        self.template_control_both_radio = RadioButton()
        self.template_control_both_radio.Text = "Ambos"
        self.template_control_both_radio.Location = Point(230, 25)
        self.template_control_both_radio.Size = Size(110, 20)
        template_options_group.Controls.Add(self.template_control_both_radio)
        
        # Checkbox aislar para plantillas
        self.template_isolate_checkbox = CheckBox()
        self.template_isolate_checkbox.Text = "Aislar (ocultar todos los demas)"
        self.template_isolate_checkbox.Location = Point(350, 25)
        self.template_isolate_checkbox.Size = Size(250, 20)
        template_options_group.Controls.Add(self.template_isolate_checkbox)
        
        # Filtro rapido para plantillas
        template_filter_label = Label()
        template_filter_label.Text = "Filtro rapido:"
        template_filter_label.Location = Point(10, 55)
        template_filter_label.Size = Size(100, 20)
        template_options_group.Controls.Add(template_filter_label)
        
        self.template_filter_textbox = TextBox()
        self.template_filter_textbox.Location = Point(120, 53)
        self.template_filter_textbox.Size = Size(300, 25)
        template_options_group.Controls.Add(self.template_filter_textbox)
        
        apply_template_filter_btn = Button()
        apply_template_filter_btn.Text = "Filtrar"
        apply_template_filter_btn.Location = Point(430, 52)
        apply_template_filter_btn.Size = Size(80, 25)
        apply_template_filter_btn.Click += self.apply_template_filter
        template_options_group.Controls.Add(apply_template_filter_btn)
        
        # Presets de configuracion
        presets_label = Label()
        presets_label.Text = "Configuraciones rapidas:"
        presets_label.Location = Point(10, 90)
        presets_label.Size = Size(150, 20)
        template_options_group.Controls.Add(presets_label)
        
        preset_arq_btn = Button()
        preset_arq_btn.Text = "Solo ARQ"
        preset_arq_btn.Location = Point(170, 88)
        preset_arq_btn.Size = Size(80, 25)
        preset_arq_btn.Click += lambda s, e: self.apply_preset_filter("ARQ")
        template_options_group.Controls.Add(preset_arq_btn)
        
        preset_mep_btn = Button()
        preset_mep_btn.Text = "Solo MEP"
        preset_mep_btn.Location = Point(260, 88)
        preset_mep_btn.Size = Size(80, 25)
        preset_mep_btn.Click += lambda s, e: self.apply_preset_filter("MEP")
        template_options_group.Controls.Add(preset_mep_btn)
        
        preset_est_btn = Button()
        preset_est_btn.Text = "Solo EST"
        preset_est_btn.Location = Point(350, 88)
        preset_est_btn.Size = Size(80, 25)
        preset_est_btn.Click += lambda s, e: self.apply_preset_filter("EST")
        template_options_group.Controls.Add(preset_est_btn)
        
        preset_all_btn = Button()
        preset_all_btn.Text = "Mostrar Todos"
        preset_all_btn.Location = Point(440, 88)
        preset_all_btn.Size = Size(100, 25)
        preset_all_btn.Click += self.select_all_link_types
        template_options_group.Controls.Add(preset_all_btn)
        
        preset_none_btn = Button()
        preset_none_btn.Text = "Ocultar Todos"
        preset_none_btn.Location = Point(550, 88)
        preset_none_btn.Size = Size(100, 25)
        preset_none_btn.Click += self.clear_link_types_selection
        template_options_group.Controls.Add(preset_none_btn)
    
    def on_tab_changed(self, sender, e):
        """Evento cuando se cambia de tab"""
        if self.tab_control.SelectedTab == self.templates_tab:
            self.status_label.Text = "Modo Plantillas - Los cambios afectarán a todas las vistas que usen estas plantillas"
        else:
            self.status_label.Text = "Modo Vistas - Los cambios solo afectarán a las vistas seleccionadas"
    
    def setup_tooltips(self):
        """Configurar tooltips informativos"""
        tooltip = ToolTip()
        tooltip.SetToolTip(self.filter_textbox, 
                          "Ingresa parte del nombre del vinculo (ej: MEP, ARQ)")
        tooltip.SetToolTip(self.isolate_checkbox,
                          "Oculta TODOS los vinculos excepto los seleccionados")
        tooltip.SetToolTip(self.control_main_radio,
                          "Controla la casilla principal del vinculo completo")
        tooltip.SetToolTip(self.control_workset_radio,
                          "Controla las casillas de worksets individuales")
        tooltip.SetToolTip(self.template_control_main_radio,
                          "Controla la casilla principal del vinculo en plantillas")
        tooltip.SetToolTip(self.template_control_workset_radio,
                          "Controla las casillas de worksets en plantillas")
        tooltip.SetToolTip(self.template_isolate_checkbox,
                          "Oculta TODOS los vinculos excepto los seleccionados en plantillas")
        tooltip.SetToolTip(self.template_filter_textbox,
                          "Filtra las plantillas por nombre")
    
    def load_data(self):
        """Cargar vistas, plantillas y vínculos"""
        self.reload_views(None, None)
        self.load_links_with_status()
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
        """Cargar tipos de vinculos para plantillas con estado visual"""
        self.link_types_listbox.Items.Clear()
        self.link_types_data = []
        
        # Obtener todos los tipos de vinculos
        todos_los_vinculos = DB.FilteredElementCollector(self.doc).OfClass(DB.RevitLinkType).ToElements()
        
        # Obtener vista activa para mostrar estado
        active_view = self.doc.ActiveView
        
        # Ordenar por nombre
        vinculos_ordenados = sorted(todos_los_vinculos, 
                                   key=lambda x: DB.Element.Name.GetValue(x) if hasattr(DB.Element, 'Name') else x.Name)
        
        for link_type in vinculos_ordenados:
            try:
                nombre = DB.Element.Name.GetValue(link_type) if hasattr(DB.Element, 'Name') else link_type.Name
                
                # Obtener estado si hay vista activa
                if active_view and active_view.ViewType != DB.ViewType.Schedule:
                    status = get_link_visibility_status(active_view, link_type)
                    
                    # Agregar indicador visual
                    if status["overall_status"] == "hidden":
                        display_name = "🔴 " + nombre
                    elif status["overall_status"] == "partial":
                        display_name = "🟡 " + nombre
                    else:
                        display_name = "🟢 " + nombre
                else:
                    display_name = "⚪ " + nombre
                
                self.link_types_listbox.Items.Add(display_name)
                self.link_types_data.append(link_type)
            except:
                self.link_types_listbox.Items.Add("⚪ Vinculo " + str(link_type.Id.IntegerValue))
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
                
                # Obtener estado si hay vista activa
                if active_view and active_view.ViewType != DB.ViewType.Schedule:
                    status = get_link_visibility_status(active_view, link)
                    self.link_status_cache[link.Id.IntegerValue] = status
                    
                    # Agregar indicador visual
                    if status["overall_status"] == "hidden":
                        display_name = "🔴 " + link_name
                    elif status["overall_status"] == "partial":
                        display_name = "🟡 " + link_name
                    else:
                        display_name = "🟢 " + link_name
                else:
                    display_name = "⚪ " + link_name
                
                self.links_listbox.Items.Add(display_name)
                self.link_names.append(display_name)
                self.links_data.append(link)
                
            except:
                self.links_listbox.Items.Add("⚪ Vínculo " + str(link.Id.IntegerValue))
                self.link_names.append("Vínculo " + str(link.Id.IntegerValue))
                self.links_data.append(link)
    
    def refresh_link_status(self):
        """Actualizar estado de vínculos"""
        self.links_listbox.Items.Clear()
        self.load_links_with_status()
    
    def refresh_templates(self, sender, e):
        """Actualizar lista de plantillas"""
        self.load_templates()
        self.status_label.Text = "Lista de plantillas actualizada"
    
    def apply_filter(self, sender, e):
        """Aplicar filtro por nombre en vistas"""
        pattern = self.filter_textbox.Text
        if not pattern:
            return
        
        exclude = self.filter_exclude_radio.Checked
        
        # Filtrar vínculos
        filtered = filter_links_by_name(self.links_data, pattern, exclude)
        
        # Actualizar selección
        self.links_listbox.ClearSelected()
        for i, link in enumerate(self.links_data):
            if link in filtered:
                self.links_listbox.SetSelected(i, True)
        
        self.status_label.Text = "Filtro aplicado: {0} vínculos seleccionados".format(len(filtered))
    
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
        self.link_types_listbox.ClearSelected()
        count = 0
        for i in range(self.link_types_listbox.Items.Count):
            if pattern.lower() in self.link_types_listbox.Items[i].lower():
                self.link_types_listbox.SetSelected(i, True)
                count += 1
        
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
            self.link_types_listbox.SetSelected(i, True)
    
    def clear_link_types_selection(self, sender, e):
        """Limpiar selección de tipos de vínculos"""
        self.link_types_listbox.ClearSelected()
    
    def get_selected_items(self):
        """Obtener elementos seleccionados según el tab activo"""
        if self.tab_control.SelectedTab == self.templates_tab:
            # Modo plantillas
            selected_templates = []
            for i in self.templates_listbox.SelectedIndices:
                selected_templates.append(self.templates_data[i])
            
            selected_link_types = []
            for i in self.link_types_listbox.SelectedIndices:
                selected_link_types.append(self.link_types_data[i])
            
            return selected_templates, selected_link_types, "templates"
        else:
            # Modo vistas
            selected_views = []
            for i in self.views_listbox.SelectedIndices:
                selected_views.append(self.views_data[i])
            
            selected_links = []
            for i in self.links_listbox.SelectedIndices:
                selected_links.append(self.links_data[i])
            
            return selected_views, selected_links, "views"
    
    def quick_reset(self, sender, e):
        """Reset rápido de vista activa"""
        doc = self.doc
        view = doc.ActiveView
        
        if not view or view.ViewType == DB.ViewType.Schedule:
            MessageBox.Show("No hay vista activa válida", "Error",
                          MessageBoxButtons.OK, MessageBoxIcon.Warning)
            return
        
        result = MessageBox.Show("¿Resetear TODA la visibilidad de vínculos en la vista activa?",
                                "Confirmar Reset", 
                                MessageBoxButtons.YesNo, MessageBoxIcon.Question)
        
        if result != DialogResult.Yes:
            return
        
        with revit.Transaction("Reset visibilidad"):
            # Mostrar categoría
            link_category = doc.Settings.Categories.get_Item(DB.BuiltInCategory.OST_RvtLinks)
            view.SetCategoryHidden(link_category.Id, False)
            
            # Mostrar todos los vínculos
            all_links = list(DB.FilteredElementCollector(doc).OfClass(DB.RevitLinkInstance))
            
            for link in all_links:
                control_link_visibility(view, link, mode="both", action="show")
        
        self.status_label.Text = "Vista activa reseteada"
        self.refresh_link_status()
    
    def copy_settings(self, sender, e):
        """Copiar configuración entre vistas"""
        source_view = self.doc.ActiveView
        
        if not source_view or source_view.ViewType == DB.ViewType.Schedule:
            MessageBox.Show("Vista activa no válida como origen",
                          "Error", MessageBoxButtons.OK, MessageBoxIcon.Warning)
            return
        
        selected_views, _, mode = self.get_selected_items()
        
        if mode != "views" or not selected_views:
            MessageBox.Show("Selecciona vistas destino en la pestaña VISTAS",
                          "Error", MessageBoxButtons.OK, MessageBoxIcon.Warning)
            return
        
        with revit.Transaction("Copiar configuración de vínculos"):
            all_links = list(DB.FilteredElementCollector(self.doc).OfClass(DB.RevitLinkInstance))
            
            for target_view in selected_views:
                if target_view.Id == source_view.Id:
                    continue
                
                for link in all_links:
                    source_type = self.doc.GetElement(link.GetTypeId())
                    if source_type:
                        is_type_hidden = source_type.IsHidden(source_view)
                        type_ids = List[DB.ElementId]()
                        type_ids.Add(link.GetTypeId())
                        
                        if is_type_hidden:
                            target_view.HideElements(type_ids)
                        else:
                            target_view.UnhideElements(type_ids)
                    
                    is_instance_hidden = link.IsHidden(source_view)
                    instance_ids = List[DB.ElementId]()
                    instance_ids.Add(link.Id)
                    
                    if is_instance_hidden:
                        target_view.HideElements(instance_ids)
                    else:
                        target_view.UnhideElements(instance_ids)
        
        self.status_label.Text = "Configuración copiada a {0} vista(s)".format(len(selected_views))
    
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

        # --- helper: escribir SOLO al panel ---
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
        log("="*70)
        log("ANALISIS DE VISIBILIDAD EN PLANTILLAS")
        log("="*70)

        all_link_types = self.link_types_data if not selected_link_types else selected_link_types

        for template in selected_templates:
            log("")
            try:    log("Plantilla: " + template.Name)
            except: log("Plantilla: (sin nombre)")
            log("-"*50)

            visible_count = 0
            hidden_count  = 0

            for link_type in all_link_types:
                try:
                    nombre = DB.Element.Name.GetValue(link_type) if hasattr(DB.Element, 'Name') else link_type.Name
                    is_hidden = link_type.IsHidden(template)

                    color  = Color.FromArgb(200,0,0) if is_hidden else Color.FromArgb(0,128,0)
                    symbol = "[HIDDEN]" if is_hidden else "[VISIBLE]"

                    # ⇩⇩ NUEVO: separador como en VISTAS
                    _append_tpl("")

                    _append_tpl(symbol + " ", color, True, False)
                    _append_tpl(nombre + ":", color, True, True)

                    _append_tpl("  Estado: ", None, False, False)
                    _append_tpl("Oculto" if is_hidden else "Visible", color, True, True)

                    if is_hidden: hidden_count += 1
                    else:         visible_count += 1
                except Exception as ex:
                    log("  Error: " + str(ex))

            # --- Vistas que usan esta plantilla ---
            _append_tpl(u"─"*70, Color.FromArgb(180,180,180))
            
            try:
                views_using_tpl = []
                col = DB.FilteredElementCollector(self.doc).OfClass(DB.View)
                for v in col:
                    if (not v.IsTemplate) and (v.ViewTemplateId == template.Id):
                        # Opción: excluir planillas/cuadros
                        # if v.ViewType == DB.ViewType.Schedule: continue
                        views_using_tpl.append(v.Name)
            except:
                views_using_tpl = []

            if views_using_tpl:
                log("  Usada por {0} vista(s):".format(len(views_using_tpl)))
                for nm in sorted(views_using_tpl)[:50]:   # límite para no desbordar el panel
                    log("    • " + nm)
                if len(views_using_tpl) > 50:
                    log("    ... y {0} más".format(len(views_using_tpl) - 50))
            else:
                log("  (No hay vistas que usen esta plantilla)")

        _append_tpl("")
        log("="*70)


    def analyze_views_visibility(self, selected_views, selected_links):
        """Analizar visibilidad en vistas"""
        if not selected_views:
            selected_views = [self.doc.ActiveView] if self.doc.ActiveView else []
        
        if not selected_views or selected_views[0].ViewType == DB.ViewType.Schedule:
            MessageBox.Show("Selecciona al menos una vista válida",
                          "Error", MessageBoxButtons.OK, MessageBoxIcon.Warning)
            return
        """
        output = script.get_output()
        try:
            output.close_others()
        except:
            pass
        try:
            output.show()
        except:
            pass
        try:
            output.print_md(" ")
        except:
            pass
            """
        # Fuerza apertura/visibilidad de la consola:
        # Limpia el panel de resultados (si existe)
        try:
            if hasattr(self, "analysis_box_views") and self.analysis_box_views:
                self.analysis_box_views.Clear()
        except:
            pass

        # ===== Helpers de salida con color =====
        def _append_text(text, color=None, bold=False, newline=True):
            # Consola
            """try:
                if newline:
                    print(text)
                else:
                    import sys
                    sys.stdout.write(text); sys.stdout.flush()
            except:
                pass"""
            # Panel (RichTextBox)
            try:
                rtb = self.analysis_box_views
                rtb.SelectionStart = rtb.TextLength
                rtb.SelectionLength = 0
                rtb.SelectionColor = color if color else Color.Black
                rtb.SelectionFont  = Font(rtb.Font, FontStyle.Bold if bold else FontStyle.Regular)
                rtb.AppendText(text + ("\r\n" if newline else ""))
                # reset
                rtb.SelectionColor = Color.Black
                rtb.SelectionFont  = Font(rtb.Font, FontStyle.Regular)
                rtb.ScrollToCaret()
            except:
                pass

        def log(line):
            _append_text(line, None, False, True)
        # =======================================

        # Cabecera del informe
        log("="*70)
        log("ANALISIS DE VISIBILIDAD EN VISTAS")
        log("="*70)
        links_to_analyze = selected_links if selected_links else self.links_data

        for view in selected_views:
            log("")
            try:
                log("Vista: " + view.Name)
            except:
                log("Vista: (sin nombre)")
            log("-"*50)

            try:
                link_category = self.doc.Settings.Categories.get_Item(DB.BuiltInCategory.OST_RvtLinks)
                category_hidden = view.GetCategoryHidden(link_category.Id)
                log("Categoria OST_RvtLinks: " + ("OCULTA" if category_hidden else "VISIBLE"))
            except:
                log("Categoria OST_RvtLinks: (no disponible)")

            for link in links_to_analyze:
                try:
                    try:
                        link_name = self.get_link_name(link)
                    except:
                        link_name = "Vinculo"

                    status = get_link_visibility_status(view, link)
                    s = status.get("overall_status")
                    if s == "hidden":
                        symbol = "[HIDDEN]"
                    elif s == "partial":
                        symbol = "[PARTIAL]"
                    else:
                        symbol = "[VISIBLE]"

                    log("")
                    # color del estado
                    if s == "hidden":
                        color_estado = Color.FromArgb(200, 0, 0)      # rojo
                    elif s == "partial":
                        color_estado = Color.FromArgb(200, 140, 0)    # ámbar
                    else:
                        color_estado = Color.FromArgb(0, 128, 0)      # verde

                    # título de la línea del vínculo (mismo renglón)
                    _append_text("%s " % symbol, color_estado, True, False)      # sin salto
                    _append_text("%s:" % link_name, color_estado, True, True)    # con salto

                    # Principal (colorea solo Visible/Oculto)
                    _append_text("  Principal: ", None, False, False)
                    if status.get("main_hidden"):
                        _append_text("Oculto", Color.FromArgb(200, 0, 0), True, True)
                    else:
                        _append_text("Visible", Color.FromArgb(0, 128, 0), True, True)

                    # Workset (colorea solo Visible/Oculto)
                    _append_text("  Workset:   ", None, False, False)
                    if status.get("workset_hidden"):
                        _append_text("Oculto", Color.FromArgb(200, 0, 0), True, True)
                    else:
                        _append_text("Visible", Color.FromArgb(0, 128, 0), True, True)
                    if status.get("category_hidden"):
                        log("  Categoria oculta (anula todo)")
                except Exception as ex:
                    try:
                        log("  Error analizando vinculo: " + str(ex))
                    except:
                        log("  Error analizando vinculo.")

        log("")
        log("="*70)
    
    def apply_operation(self, sender, e):
        """Aplicar operación sin cerrar la ventana"""
        items1, items2, mode = self.get_selected_items()
        
        if mode == "templates":
            self.apply_template_operation(items1, items2, close_after=False)
        else:
            self.apply_view_operation(items1, items2, close_after=False)
    
    def execute_operation(self, sender, e):
        """Ejecutar operación y cerrar la ventana"""
        items1, items2, mode = self.get_selected_items()
        
        if mode == "templates":
            self.apply_template_operation(items1, items2, close_after=True)
        else:
            self.apply_view_operation(items1, items2, close_after=True)
    
    def apply_view_operation(self, selected_views, selected_links, close_after=False):
        """Aplicar operacion en vistas - comportamiento simplificado"""
        if not selected_views:
            MessageBox.Show("Selecciona al menos una vista", "Error",
                          MessageBoxButtons.OK, MessageBoxIcon.Warning)
            return
        
        # Determinar modo
        if self.control_main_radio.Checked:
            mode = "main"
        elif self.control_workset_radio.Checked:
            mode = "workset"
        else:
            mode = "both"
        
        if close_after:
            # Confirmar
            message = "¿Aplicar cambios en VISTAS?\n\n"
            message += "Vistas: {0}\n".format(len(selected_views))
            message += "Vinculos visibles: {0}\n".format(len(selected_links))
            message += "Control: {0}\n".format(mode.upper())
            message += "\nLos vinculos NO seleccionados seran OCULTADOS"
            
            if self.isolate_checkbox.Checked:
                message += "\n⚠ Modo aislar activo"
            
            result = MessageBox.Show(message, "Confirmar Operacion",
                                   MessageBoxButtons.YesNo, MessageBoxIcon.Question)
            
            if result != DialogResult.Yes:
                return
        
        self.perform_view_operation(selected_views, selected_links, mode, close_after)
    
    def apply_template_operation(self, selected_templates, selected_link_types, close_after=False):
        """Aplicar operacion en plantillas"""
        if not selected_templates:
            MessageBox.Show("Selecciona al menos una plantilla", "Error",
                          MessageBoxButtons.OK, MessageBoxIcon.Warning)
            return
        
        # Determinar modo
        if self.template_control_main_radio.Checked:
            mode = "main"
        elif self.template_control_workset_radio.Checked:
            mode = "workset"
        else:
            mode = "both"
        
        if close_after:
            # Confirmar
            message = "¿Aplicar cambios en PLANTILLAS?\n\n"
            message += "Plantillas: {0}\n".format(len(selected_templates))
            message += "Vinculos visibles: {0}\n".format(len(selected_link_types))
            message += "Control: {0}\n".format(mode.upper())
            message += "\n⚠ Los vinculos NO seleccionados seran OCULTADOS"
            
            if self.template_isolate_checkbox.Checked:
                message += "\n⚠ Modo aislar activo"
            
            result = MessageBox.Show(message, "Confirmar Operacion en Plantillas",
                                   MessageBoxButtons.YesNo, MessageBoxIcon.Question)
            
            if result != DialogResult.Yes:
                return
        
        self.perform_template_operation(selected_templates, selected_link_types, mode, close_after)
    
    def perform_view_operation(self, views, links, mode, close_after=True):
        """Ejecutar operacion en vistas - omite vistas con plantilla"""
        successful = 0
        failed = 0
        skipped = 0

        transaction_name = "Control de vinculos en vistas: {0}".format(mode)
        invalid = DB.ElementId.InvalidElementId

        with revit.Transaction(transaction_name):
            # Obtener todos los vínculos
            all_links = list(DB.FilteredElementCollector(self.doc).OfClass(DB.RevitLinkInstance))

            # Si está marcado aislar, solo trabajar con los seleccionados
            if self.isolate_checkbox.Checked:
                links_to_show = links
                links_to_hide = [l for l in all_links if l not in links]
            else:
                selected_ids = {link.Id for link in links}
                links_to_show = links
                links_to_hide = [l for l in all_links if l.Id not in selected_ids]

            for view in views:
                # Omitir vistas que usan plantilla
                try:
                    if view.ViewTemplateId != invalid:
                        skipped += 1
                        continue
                except:
                    # Si algo falla al consultar la plantilla, por seguridad omitimos
                    skipped += 1
                    continue

                # Mostrar los seleccionados
                for link in links_to_show:
                    try:
                        result = control_link_visibility(view, link, mode=mode, action="show")
                        if "error" not in result:
                            successful += 1
                        else:
                            failed += 1
                    except:
                        failed += 1

                # Ocultar los no seleccionados
                for link in links_to_hide:
                    try:
                        result = control_link_visibility(view, link, mode=mode, action="hide")
                        if "error" not in result:
                            successful += 1
                        else:
                            failed += 1
                    except:
                        failed += 1

        self.status_label.Text = "Vistas: {0} ok, {1} fallidas | {2} con plantilla omitidas".format(successful, failed, skipped)

        if close_after:
            # Si tu show_results abre consola, puedes comentar la siguiente línea para evitarlo:
            # self.show_results(successful, failed, mode, "aplicar", "vistas")
            self.DialogResult = DialogResult.OK
            self.Close()
        else:
            self.refresh_link_status()

    
    def perform_template_operation(self, templates, visible_link_types, mode, close_after=True):
        """Ejecutar operacion en plantillas con control de modo"""
        successful = 0
        failed = 0
        
        # Obtener todos los tipos de vinculos
        all_link_types = self.link_types_data
        
        # IDs de vinculos que deben estar visibles
        if self.template_isolate_checkbox.Checked:
            # En modo aislar, solo los seleccionados
            ids_vinculos_visibles = {link.Id for link in visible_link_types}
        else:
            ids_vinculos_visibles = {link.Id for link in visible_link_types}
        
        with revit.TransactionGroup("Actualizar visibilidad en plantillas"):
            for plantilla in templates:
                with revit.Transaction("Modificar plantilla: " + plantilla.Name):
                    categoria_vinculo = DB.Category.GetCategory(self.doc, DB.BuiltInCategory.OST_RvtLinks)
                    
                    # Asegurar que la categoria este visible
                    if plantilla.GetCategoryHidden(categoria_vinculo.Id):
                        plantilla.SetCategoryHidden(categoria_vinculo.Id, False)
                    
                    for link_type in all_link_types:
                        try:
                            element_ids = List[DB.ElementId]()
                            element_ids.Add(link_type.Id)
                            
                            if link_type.Id in ids_vinculos_visibles:
                                # Mostrar vinculo
                                plantilla.UnhideElements(element_ids)
                                successful += 1
                            else:
                                # Ocultar vinculo
                                plantilla.HideElements(element_ids)
                                successful += 1
                        except:
                            failed += 1
        
        self.status_label.Text = "Plantillas: {0} operaciones exitosas, {1} fallidas".format(successful, failed)
        
        if close_after:
            self.show_template_results(templates, visible_link_types, successful, failed)
            self.DialogResult = DialogResult.OK
            self.Close()
    
    def show_results(self, successful, failed, mode, action, target_type):
        """Mostrar resultados para vistas"""
        #output = script.get_output()
        #output.close_others()
        
        print("="*70)
        print("RESULTADOS DE OPERACIÓN EN " + target_type.upper())
        print("="*70)
        print("Modo: {0} | Acción: {1}".format(mode.upper(), action.upper()))
        print("Operaciones exitosas: {0}".format(successful))
        print("Operaciones fallidas: {0}".format(failed))
        print("="*70)
        
        if successful > 0:
            print("✅ OPERACIÓN COMPLETADA")
        else:
            print("⚠ NO SE REALIZARON CAMBIOS")
    
    def show_template_results(self, templates, visible_links, successful, failed):
        """Mostrar resultados para plantillas"""
        #output = script.get_output()
        #output.close_others()
        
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
        print("✅ PLANTILLAS ACTUALIZADAS")
        print("Las vistas que usen estas plantillas reflejarán los cambios")
        print("="*70)
    
    def get_link_name(self, link):
        """Obtener nombre del vínculo"""
        try:
            linked_doc = link.GetLinkDocument()
            if linked_doc:
                return linked_doc.Title
            else:
                link_type = self.doc.GetElement(link.GetTypeId())
                return link_type.Name if link_type else "Vinculo"
        except:
            return "Vinculo " + str(link.Id.IntegerValue)
    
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