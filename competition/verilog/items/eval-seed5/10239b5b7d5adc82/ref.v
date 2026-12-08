module logic_14df20 (
    input clk,
    input clr,
    input sel,
    output [2:0] z
);
  reg [2:0] st;
  reg [2:0] o;
  always @(posedge clk) begin
    if (clr) st <= 3'd0;
    else
      case (st)
        3'd0: case (sel) 1'd0: st <= 3'd3; 1'd1: st <= 3'd1; endcase
        3'd1: case (sel) 1'd0: st <= 3'd2; 1'd1: st <= 3'd0; endcase
        3'd2: case (sel) 1'd0: st <= 3'd0; 1'd1: st <= 3'd4; endcase
        3'd3: case (sel) 1'd0: st <= 3'd0; 1'd1: st <= 3'd2; endcase
        3'd4: case (sel) 1'd0: st <= 3'd2; 1'd1: st <= 3'd5; endcase
        3'd5: case (sel) 1'd0: st <= 3'd1; 1'd1: st <= 3'd0; endcase
        default: st <= 3'd0;
      endcase
  end
  always @* begin
    case (st)
      3'd0: o = 3'd1;
      3'd1: o = 3'd6;
      3'd2: o = 3'd2;
      3'd3: o = 3'd5;
      3'd4: o = 3'd0;
      3'd5: o = 3'd7;
      default: o = 3'd0;
    endcase
  end
  assign z = o;
endmodule
