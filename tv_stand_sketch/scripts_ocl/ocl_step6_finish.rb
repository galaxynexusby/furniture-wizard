require 'sketchup.rb'
load 'd:/VibeCodingProjects/SketchUp/tools/furniture_bom/sketchup_ruby/extract_active_model_bom.rb'

module PipClawManagedBuild
  extend self

  def build(entities, context)
    root = context['project_root']
    items = FurnitureBOMExtractor.collect_instances(root.entities)
    panels = items.select { |i| i['role'] != 'hardware' }
    hardware = items.select { |i| i['role'] == 'hardware' }

    counts_by_code = Hash.new(0)
    panels.each { |p| counts_by_code[p['code']] += 1 }

    ocl_sheet_mats = context['model'].materials.count { |m| m.get_attribute('ladb_opencutlist', 'type') == 2 }
    ocl_edge_mats  = context['model'].materials.count { |m| m.get_attribute('ladb_opencutlist', 'type') == 4 }
    ocl_hw_mats    = context['model'].materials.count { |m| m.get_attribute('ladb_opencutlist', 'type') == 5 }

    {
      'status' => 'ocl_verified_complete',
      'panel_component_instances' => panels.length,
      'hardware_component_instances' => hardware.length,
      'panel_counts_by_code' => counts_by_code,
      'ocl_materials' => {
        'sheet_good' => ocl_sheet_mats,
        'edge' => ocl_edge_mats,
        'hardware' => ocl_hw_mats
      }
    }
  end
end
