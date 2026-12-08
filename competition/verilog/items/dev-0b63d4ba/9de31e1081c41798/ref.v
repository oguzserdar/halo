module stage_471c50 (
    input clk,
    input rst_n,
    input [1:0] x,
    output y
);
  reg [1:0] st;
  reg [0:0] o;
  always @(posedge clk) begin
    if (!rst_n) st <= 2'd0;
    else
      case (st)
        2'd0: case (x) 2'd0: st <= 2'd0; 2'd1: st <= 2'd1; 2'd2: st <= 2'd2; 2'd3: st <= 2'd2; endcase
        2'd1: case (x) 2'd0: st <= 2'd2; 2'd1: st <= 2'd2; 2'd2: st <= 2'd1; 2'd3: st <= 2'd1; endcase
        2'd2: case (x) 2'd0: st <= 2'd2; 2'd1: st <= 2'd0; 2'd2: st <= 2'd2; 2'd3: st <= 2'd0; endcase
        default: st <= 2'd0;
      endcase
  end
  always @* begin
    case (st)
      2'd0: o = 1'd0;
      2'd1: o = 1'd0;
      2'd2: o = 1'd1;
      default: o = 1'd0;
    endcase
  end
  assign y = o;
endmodule
