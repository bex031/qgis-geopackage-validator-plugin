# -*- coding: utf-8 -*-

import re
import numpy as np
from pathlib import Path
from datetime import datetime
from collections import namedtuple
from osgeo import gdal, osr
from pyproj import Transformer


class TifValidatorEngine:
    
    def __init__(self):
        gdal.DontUseExceptions()
    
    def open_dataset(self, file_path):
        try:
            dataset = gdal.Open(str(file_path), gdal.GA_ReadOnly)
            if dataset is None:
                raise Exception(f"Failed to open file: {file_path}")
            return dataset
        except Exception as e:
            raise Exception(f"Error opening {file_path}: {str(e)}")
    
    def close_dataset(self, dataset):
        if dataset is not None:
            dataset = None
    
    def get_crs(self, dataset):
        try:
            crs = dataset.GetProjection()
            osr_crs = osr.SpatialReference(wkt=crs)
            
            if osr_crs.IsProjected():
                name = osr_crs.GetAuthorityName('PROJCS')
                code = osr_crs.GetAuthorityCode('PROJCS')
            else:
                name = osr_crs.GetAuthorityName('GEOGCS')
                code = osr_crs.GetAuthorityCode('GEOGCS')
            
            return f"{name}:{code}"
        except Exception:
            return "Unknown"
    
    def check_crs(self, dataset):
        Result = namedtuple("_resultSet", ['CRS'])
        result = []
        
        code = self.get_crs(dataset)
        if code not in ["EPSG:5185", "EPSG:5186", "EPSG:5187", "EPSG:5188"]:
            result.append(Result(code))
        
        return result
    
    def check_resolution(self, dataset):
        Result = namedtuple("_resultSet", ["ResX", "ResY"])
        result = []

        filename = Path(dataset.GetFileList()[0]).name
        cell_code = filename.split('.')[0].split('_')[2]
                
        ulx, xres, xskew, uly, yskew, yres = dataset.GetGeoTransform()

        if len(cell_code) == 9:
            valid_resolutions = [(1, -1), (5, -5), (10, -10)]
            is_valid = any( round(xres,7) == vx and round(yres,7) == vy for vx, vy in valid_resolutions)
            if not is_valid:
                result.append(Result(str(xres), str(abs(yres))))
        elif len(cell_code) == 7:
            valid_resolutions = [(10, -10), (90, -90), (120, -120)]
            is_valid = any( round(xres,7) == vx and round(yres,7) == vy for vx, vy in valid_resolutions)
            if not is_valid:
                result.append(Result(str(xres), str(abs(yres))))
        else:
            result.append(Result(str(xres), str(abs(yres))))
        
        return result
    
    def get_extent_from_code(self, cell_code):
        t4 = np.array([["1", "2"], ["3", "4"]])[::-1, :]
        
        t16 = np.array([
            ["01", "02", "03", "04"],
            ["05", "06", "07", "08"],
            ["09", "10", "11", "12"],
            ["13", "14", "15", "16"]
        ])[::-1, :]
        
        t100 = np.array([
            ["001", "002", "003", "004", "005", "006", "007", "008", "009", "010"],
            ["011", "012", "013", "014", "015", "016", "017", "018", "019", "020"],
            ["021", "022", "023", "024", "025", "026", "027", "028", "029", "030"],
            ["031", "032", "033", "034", "035", "036", "037", "038", "039", "040"],
            ["041", "042", "043", "044", "045", "046", "047", "048", "049", "050"],
            ["051", "052", "053", "054", "055", "056", "057", "058", "059", "060"],
            ["061", "062", "063", "064", "065", "066", "067", "068", "069", "070"],
            ["071", "072", "073", "074", "075", "076", "077", "078", "079", "080"],
            ["081", "082", "083", "084", "085", "086", "087", "088", "089", "090"],
            ["091", "092", "093", "094", "095", "096", "097", "098", "099", "100"]
        ])[::-1, :]
        
        extent = {
            "scale": 0,
            "xmin": -1.0,
            "xmax": -1.0,
            "ymin": -1.0,
            "ymax": -1.0
        }
        
        try:
            lat = float(cell_code[0:2])
            lon = float(cell_code[2:4]) + 100
            index = np.where(t16 == cell_code[4:6])
            lat += 0.25 * index[0][0]
            lon += 0.25 * index[1][0]
            
            if len(cell_code) == 9:
                index = np.where(t100 == cell_code[6:9])
                lat += 0.025 * index[0][0]
                lon += 0.025 * index[1][0]
                extent["xmin"] = lon
                extent["xmax"] = lon + 0.025
                extent['ymin'] = lat
                extent['ymax'] = lat + 0.025
            elif len(cell_code) == 7:
                index = np.where(t4 == cell_code[6:7])
                lat += 0.125 * index[0][0]
                lon += 0.125 * index[1][0]
                extent["xmin"] = lon
                extent["xmax"] = lon + 0.125
                extent['ymin'] = lat
                extent['ymax'] = lat + 0.125
                extent['scale'] = 25000
        except Exception:
            pass
        
        return extent
    
    def check_filename(self, dataset):
        Result = namedtuple("_resultSet", ["Filename"])
        result = []
        
        try:
            filename = Path(dataset.GetFileList()[0]).name
            
            # Check basic format
            if not (
                    re.match(r'^MBT_[0-9]{4}_[0-9]{7}.tif$', filename) or 
                    re.match(r'^MBT_[0-9]{4}_[0-9]{9}.tif$', filename) or
                    re.match(r'^MBT_[0-9]{4}_[0-9]{7}_[0-9]{1,2}m.tif$', filename) or
                    re.match(r'^MBT_[0-9]{4}_[0-9]{9}_[0-9]{1,2}m.tif$', filename) or 
                    re.match(r'^IMSL_[0-9]{4}_[0-9]{7}.tif$', filename) or 
                    re.match(r'^IMSL_[0-9]{4}_[0-9]{9}.tif$', filename) or
                    re.match(r'^IMSL_[0-9]{4}_[0-9]{7}_[0-9]{1,2}m.tif$', filename) or
                    re.match(r'^IMSL_[0-9]{4}_[0-9]{9}_[0-9]{1,2}m.tif$', filename) or
                    re.match(r'^DL_[0-9]{4}_[0-9]{7}.tif$', filename) or 
                    re.match(r'^DL_[0-9]{4}_[0-9]{9}.tif$', filename) or
                    re.match(r'^DL_[0-9]{4}_[0-9]{7}_[0-9]{1,2}m.tif$', filename) or
                    re.match(r'^DL_[0-9]{4}_[0-9]{9}_[0-9]{1,2}m.tif$', filename)
                ):
                result.append(Result(filename))
                return result
            
            # Extract cell code and validate coordinates
            cell_code = filename.split('.')[0].split('_')[2]
            lat = int(cell_code[0:2])
            lon = int(cell_code[2:4]) + 100
            
            if not (30 <= lat <= 40 and 122 <= lon <= 134):
                result.append(Result(filename))
            
        except Exception:
            result.append(Result("Unknown filename"))
        
        return result
    
    def check_extent(self, dataset):
        Result = namedtuple("_resultSet", ["Expected"])
        result = []
        
        try:
            filename = Path(dataset.GetFileList()[0]).name
            cell_code = filename.split('.')[0].split('_')[2]
            extent = self.get_extent_from_code(cell_code)
            
            # Transform extent to EPSG:5186
            tf = Transformer.from_crs('EPSG:4326', 'EPSG:5186')
            bounds = np.array([
                [extent['xmin'], extent['ymin']],
                [extent['xmax'], extent['ymax']]
            ])
            bounds5186 = np.array(tf.transform(bounds[:, 1], bounds[:, 0])).T[:, ::-1]
            
            # Calculate raster extent
            ulx, xres, xskew, uly, yskew, yres = dataset.GetGeoTransform()
            r_min_x = ulx
            r_max_y = uly
            r_max_x = ulx + xres * dataset.RasterXSize
            r_min_y = uly + yres * dataset.RasterYSize
            
            # Check if raster extent contains cell code extent
            if not ((r_min_x < bounds5186[0][0] and r_min_y < bounds5186[0][1]) and
                    (r_max_x > bounds5186[1][0] and r_max_y > bounds5186[1][1])):
                expected = f"Extent From CellCode = [{np.floor(bounds5186[0])},{np.ceil(bounds5186[1])}] File Extent = [{np.floor([r_min_x,r_min_y])},{np.ceil([r_max_x, r_max_y])}]"
                result.append(Result(expected))
        
        except Exception:
            pass
        
        return result
    
    def check_band_and_dtype(self, dataset):
        Result = namedtuple("_resultSet", ['BandCount', 'DataType'])
        result = []

        band_count = dataset.RasterCount
        if band_count != 1:
            dtype_name = (
                gdal.GetDataTypeName(dataset.GetRasterBand(1).DataType)
                if band_count > 0 else "None"
            )
            result.append(Result(band_count, dtype_name))
            return result

        band = dataset.GetRasterBand(1)
        dtype = band.DataType
        
        allowed_types = [gdal.GDT_Float32] # [gdal.GDT_Float32, gdal.GDT_Float64]

        if dtype not in allowed_types:
            result.append(Result(band_count, gdal.GetDataTypeName(dtype)))

        return result
    
    def check_nodata(self, dataset):
        """MBT-VA-02-03: NoData 값 정의 여부 검증"""
        Result = namedtuple("_resultSet", ['NoData'])
        result = []

        if dataset.RasterCount < 1:
            result.append(Result("Band 없음"))
            return result

        band = dataset.GetRasterBand(1)
        nodata = band.GetNoDataValue()

        if nodata is None:
            result.append(Result("None (NoData 미정의)"))

        return result
    
    def check_filename_resolution_match(self, dataset):
        """MBT-VA-05-02: 파일명 표기 해상도(_XXm)와 실제 래스터 해상도 일치 검증"""
        Result = namedtuple("_resultSet", ['FileNameRes', 'ActualRes'])
        result = []

        filename = Path(dataset.GetFileList()[0]).name
        match = re.search(r'_(\d+)m\.tif$', filename, re.IGNORECASE)

        # 파일명에 해상도 표기가 없는 경우 check_filename에서 별도 검증하므로 통과
        if not match:
            return result

        fname_res = float(match.group(1))
        gt = dataset.GetGeoTransform()
        xres = abs(gt[1])
        yres = abs(gt[5])

        if not ( round(xres, 7) == fname_res and
                 round(yres, 7) == fname_res ):
            result.append(Result(f"{int(fname_res)}m", f"{xres}m x {yres}m"))

        return result
    
    def validate(self, file_path):
        results = {
            'filename': Path(file_path).name,
            'status': 'SUCCESS',
            'checks': [],
            'error': None
        }
        
        try:
            dataset = self.open_dataset(file_path)
            
            checks = [
                {
                    'checkID': 'MBT-VA-02-01',
                    'function': self.check_resolution,
                    'description': '해상도가 제작 지침에 따라 작성되었는지 확인한다.',
                    'level': 'Critical'
                },
                {
                    'checkID': 'MBT-VA-02-02',
                    'function': self.check_band_and_dtype,
                    'description': '단일 밴드 및 실수형(Float) 데이터 타입으로 구성되었는지 확인한다.',
                    'level': 'Critical'
                },
                {
                    'checkID': 'MBT-VA-02-03',
                    'function': self.check_nodata,
                    'description': '래스터 밴드에 NoData 값이 명시적으로 정의되어 있는지 확인한다.',
                    'level': 'Critical'
                },
                {
                    'checkID': 'MBT-VA-03-01',
                    'function': self.check_extent,
                    'description': '파일의 공간 범위가 이론상 도엽 범위를 포함하는지 확인한다.',
                    'level': 'Critical'
                },
                {
                    'checkID': 'MBT-VA-04-01',
                    'function': self.check_crs,
                    'description': '파일의 좌표계가 제작 지침에 따라 작성되었는지 확인한다.',
                    'level': 'Critical'
                },
                {
                    'checkID': 'MBT-VA-05-01',
                    'function': self.check_filename,
                    'description': '파일의 이름이 제작 지침의 명명 규칙에 적절한지 확인한다.',
                    'level': 'Critical'
                },
                {
                    'checkID': 'MBT-VA-05-02',
                    'function': self.check_filename_resolution_match,
                    'description': '파일명에 표기된 해상도와 실제 래스터의 픽셀 해상도가 일치하는지 확인한다.',
                    'level': 'Critical'
                }
            ]
            
            has_issues = False
            
            for check in checks:
                check_result = check['function'](dataset)
                
                check_data = {
                    'checkID': check['checkID'],
                    'status': 'PASS' if len(check_result) == 0 else 'FAIL',
                    'description': check['description'],
                    'level': check['level'],
                    'issues': check_result,
                    'issue_count': len(check_result)
                }
                
                results['checks'].append(check_data)
                
                if len(check_result) > 0:
                    has_issues = True
            
            if has_issues:
                results['status'] = 'FAIL'
            
            self.close_dataset(dataset)
        
        except Exception as e:
            results['status'] = 'ERROR'
            results['error'] = str(e)
        
        return results
