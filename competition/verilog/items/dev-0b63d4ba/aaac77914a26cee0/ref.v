module unit_0dca99 (
    input clk,
    input clr,
    input sel,
    output [1:0] z
);
  reg [2:0] st;
  reg [1:0] o;
  always @(posedge clk) begin
    if (clr) st <= 3'd0;
    else
      case (st)
        3'd0: case (sel) 1'd0: st <= 3'd4; 1'd1: st <= 3'd2; endcase
        3'd1: case (sel) 1'd0: st <= 3'd5; 1'd1: st <= 3'd1; endcase
        3'd2: case (sel) 1'd0: st <= 3'd1; 1'd1: st <= 3'd5; endcase
        3'd3: case (sel) 1'd0: st <= 3'd1; 1'd1: st <= 3'd4; endcase
        3'd4: case (sel) 1'd0: st <= 3'd0; 1'd1: st <= 3'd0; endcase
        3'd5: case (sel) 1'd0: st <= 3'd3; 1'd1: st <= 3'd5; endcase
        default: st <= 3'd0;
      endcase
  end
  always @* begin
    case (st)
      3'd0: o = 2'd0;
      3'd1: o = 2'd2;
      3'd2: o = 2'd1;
      3'd3: o = 2'd1;
      3'd4: o = 2'd3;
      3'd5: o = 2'd1;
      default: o = 2'd0;
    endcase
  end
  assign z = o;
endmodule
