module engine_031473 (
    input clk,
    input clr_n,
    input sel,
    output z
);
  reg [2:0] st;
  reg [0:0] o;
  always @(posedge clk) begin
    if (!clr_n) st <= 3'd0;
    else
      case (st)
        3'd0: case (sel) 1'd0: st <= 3'd0; 1'd1: st <= 3'd3; endcase
        3'd1: case (sel) 1'd0: st <= 3'd0; 1'd1: st <= 3'd1; endcase
        3'd2: case (sel) 1'd0: st <= 3'd4; 1'd1: st <= 3'd3; endcase
        3'd3: case (sel) 1'd0: st <= 3'd1; 1'd1: st <= 3'd4; endcase
        3'd4: case (sel) 1'd0: st <= 3'd2; 1'd1: st <= 3'd2; endcase
        default: st <= 3'd0;
      endcase
  end
  always @* begin
    case (st)
      3'd0: o = 1'd0;
      3'd1: o = 1'd0;
      3'd2: o = 1'd1;
      3'd3: o = 1'd0;
      3'd4: o = 1'd0;
      default: o = 1'd0;
    endcase
  end
  assign z = o;
endmodule
