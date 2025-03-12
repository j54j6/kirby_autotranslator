<?php

require "\\\\kirby-test\kirby-test\kirby\bootstrap.php";

$language     = 'de'; //This language will be exported
//Whicht type of template should be exported
$enabled_templates = [
    "article"
];

$target_path = "./data/";
$translations = [];
$exported_files = 0;
$skipped_files = 0;
foreach (site()->index() as $page) {
    if(in_array($page->template(), $enabled_templates) && $page->content($language)->has("en_translated") || $page->content($language)->has("translation_enable"))
    {
        if($page->content($language)->get('en_translated') == "false" && $page->content($language)->get('translation_enable') == "true")
        {
            $translations[] = [
                'id'      => $page->id(),
                'type'    => 'page',
                'content' => $page->content($language)->toArray(),
            ];
        
            foreach ($page->files() as $file) {
                $translations[] = [
                    'id'      => $file->id(),
                    'type'    => 'file',
                    'content' => $file->content($language)->toArray(),
                ];
            }
            $exported_files++;
        }
    }
    else if(in_array($page->template(), $enabled_templates) && (!$page->content($language)->has("En-translated") || !$page->content($language)->has("Translation-enable")))
    {
        print("Object with ID {$page->id()} doesn't have the translation fields!\n");
        print_r("-> Template: {$page->template()}\n");
        $skipped_files = 0;
    }
}

$json = json_encode($translations, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES);

$exported_file = fopen($target_path . $language . '.json', "w") or die("Error while opening File!");
fwrite($exported_file, $json);
fclose($exported_file);

echo 'The language has been exported - ';
echo 'Exported ' . $exported_files . ' and ignored ' . $skipped_files . ' Files!';
exit(0);
?>