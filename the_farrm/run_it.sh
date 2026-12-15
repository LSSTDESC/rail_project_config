rail-project build --flavor all the_farrm/the_farrm.yaml
rail-project run pz --flavor rubin --selection gold the_farrm/the_farrm.yaml
rail-project run pz --flavor cosmos --selection gold the_farrm/the_farrm.yaml
mkdir ~/pz/projects/the_farrm/plots
rail-plot make-plot-groups-for-project --output-yaml ~/pz/projects/the_farrm/plots/pz_plots.yaml --plotter-yaml-path plotting/pz_plots.yaml --split-mode by_flavor the_farrm/the_farrm.yaml 
rail-plot run --save-plots --purge-plots --make-html ~/pz/projects/the_farrm/plots/pz_plots.yaml
cp -r ~/pz/projects/the_farrm/plots ~/public_html/super_secret/plots/the_farrm
chmod -R o+r ~/public_html/super_secret/plots/the_farrm
