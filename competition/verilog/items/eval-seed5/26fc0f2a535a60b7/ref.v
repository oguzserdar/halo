module unit_0e8b9e (
    input clk,
    input clr,
    input sel,
    output z
);
  reg [1:0] st;
  reg [0:0] o;
  always @(posedge clk) begin
    if (clr) st <= 2'd0;
    else
      case (st)
        2'd0: case (sel) 1'd0: st <= 2'd3; 1'd1: st <= 2'd0; endcase
        2'd1: case (sel) 1'd0: st <= 2'd3; 1'd1: st <= 2'd2; endcase
        2'd2: case (sel) 1'd0: st <= 2'd0; 1'd1: st <= 2'd1; endcase
        2'd3: case (sel) 1'd0: st <= 2'd2; 1'd1: st <= 2'd0; endcase
        default: st <= 2'd0;
      endcase
  end
  always @* begin
    case (st)
      2'd0: o = 1'd0;
      2'd1: o = 1'd0;
      2'd2: o = 1'd1;
      2'd3: o = 1'd0;
      default: o = 1'd0;
    endcase
  end
  assign z = o;
endmodule
